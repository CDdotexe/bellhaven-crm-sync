"""Compare the website with the CRM and decide what, if anything, to propose.

Pure rules, no network: match(locations, accounts, contacts) returns
  outcomes  - one row for every location and every Bellhaven account
  proposals - the rows that need a person's decision

Outcomes: no_change, fix, chow (change of ownership), new, duplicate,
dropped (no longer listed), resolved (already handled on an earlier run).
"""
import hashlib
import json
import re
from collections import defaultdict
from difflib import SequenceMatcher

import settings
import sop


class MatchError(Exception):
    pass


# --- Text helpers -------------------------------------------------------
def norm(text):
    """Lowercase, '&' -> 'and', drop punctuation, single spaces."""
    text = (text or "").lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


def norm_street(street):
    """'1250 Northwest Franklin St.' -> '1250 nw franklin st'"""
    return " ".join(settings.STREET_WORDS.get(w, w) for w in norm(street).split())


def similarity(a, b):
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def digits(phone):
    return re.sub(r"\D", "", phone or "")


def split_street(street):
    """('1250', 'nw franklin st'); number is '' for a PO Box."""
    words = norm_street(street).split()
    if words and words[0].isdigit():
        return words[0], " ".join(words[1:])
    return "", " ".join(words)


def same_street(street_a, street_b):
    num_a, name_a = split_street(street_a)
    num_b, name_b = split_street(street_b)
    if not num_a or num_a != num_b:
        return False
    return SequenceMatcher(None, name_a, name_b).ratio() >= settings.STREET_NAME_MIN


# --- The two ways a location can match an account -----------------------
def address_match(loc, acct):
    """Same street (number and name) and same zip."""
    return same_street(loc["street"], acct["billing_street"]) and loc["zip"] == acct["billing_zip"]


def fallback_match(loc, acct, contact_names):
    """Same city and name, plus a matching phone or administrator.

    Catches the right account when its address is wrong in the CRM
    (a typo in the zip, a PO Box). A name alone never matches.
    """
    same_city = (norm(loc["city"]) == norm(acct["billing_city"])
                 and loc["state"] == acct["billing_state"])
    same_name = similarity(loc["name"], acct["name"]) >= settings.FALLBACK_NAME_MIN
    return same_city and same_name and (
        phone_matches(loc, acct) or admin_matches(loc, acct, contact_names))


def phone_matches(loc, acct):
    return bool(digits(loc["phone"])) and digits(loc["phone"]) == digits(acct["phone"])


def admin_matches(loc, acct, contact_names):
    return norm(loc["administrator"]) in contact_names[acct["account_id"]]


# --- Small builders -----------------------------------------------------
def short(acct):
    return f'{acct["name"]} ({acct["account_id"]})'


def where(acct):
    return (f'{acct["billing_street"]}, {acct["billing_city"]} '
            f'{acct["billing_state"]} {acct["billing_zip"]}')


def crm_care_types(loc):
    return [settings.CARE_TYPE_MAP[c] for c in loc["care"] if c in settings.CARE_TYPE_MAP]


def new_account_body(loc, bellhaven_id):
    care = crm_care_types(loc)
    return {
        "name": loc["name"],
        "parent_id": bellhaven_id,
        "billing_street": loc["street"],
        "billing_city": loc["city"],
        "billing_state": loc["state"],
        "billing_zip": loc["zip"],
        "care_type": care[0] if care else "",
        "phone": loc["phone"],
        "status": "Active",
    }


def make_proposal(kind, subject, title, reason, changes, evidence, action,
                  account=None, location=None, judgment_call=False):
    # The fingerprint is the facts behind the proposal: which account, and
    # the ids and values that would be written. A decided proposal only
    # comes back if these change. Display text (names, reasons, evidence)
    # is left out, so renaming an account does not reopen old decisions.
    written = {k: action.get(k) for k in ("body", "link_to", "create_body", "correct_parent_id")}
    facts = json.dumps([kind, subject, written], sort_keys=True)
    return {
        "key": f"{kind}:{subject}",
        "fingerprint": hashlib.sha1(facts.encode()).hexdigest(),
        "kind": kind,
        "subject": subject,
        "title": title,
        "reason": reason,
        "changes": changes,          # [{field, current, proposed}] shown to the reviewer
        "evidence": evidence,        # plain sentences
        "action": action,            # what writer.apply() will do if approved
        "revenue": account["lifetime_revenue"] if account else None,
        "ar": account["outstanding_ar"] if account else None,
        "snapshot": account,         # the account as it was when proposed
        "location": location,
        "judgment_call": judgment_call,
        "after": None,               # title of the proposal to approve first, if any
        "sort": [title, 0, title],   # building, then survivor before its copies
    }


def link_target(account, parent_id, parent_label, street, zip_code):
    """What the account we point at must still look like when we write.

    The writer re-reads it and refuses to link if it is no longer an
    active, unlinked account at this address under this parent.
    """
    return {"account_id": account["account_id"], "name": account["name"],
            "parent_id": parent_id, "parent_name": parent_label,
            "street": street, "zip": zip_code}


def change(field, current, proposed):
    return {"field": field, "current": current, "proposed": proposed}


# --- The matcher --------------------------------------------------------
def match(locations, accounts, contacts):
    S = settings
    # The scraper already refuses blank fields. Checked again here because a
    # blank name would otherwise become a proposal to blank a CRM name.
    for loc in locations:
        values = [loc[f] for f in ("name", "street", "city", "state", "zip",
                                   "administrator", "phone")] + list(loc["care"])
        if not loc["care"] or not all(str(v).strip() for v in values):
            raise MatchError(f"website location {loc.get('slug')!r} has a blank field")
    bellhaven = [a for a in accounts if a["name"] == S.BELLHAVEN_PARENT_NAME]
    if len(bellhaven) != 1:
        raise MatchError(f"expected one '{S.BELLHAVEN_PARENT_NAME}' account, found {len(bellhaven)}")
    bell_id = bellhaven[0]["account_id"]
    by_id = {a["account_id"]: a for a in accounts}

    def parent_name(acct):
        parent = by_id.get(acct["parent_id"])
        return parent["name"] if parent else "(no parent)"

    contact_names = defaultdict(set)
    for c in contacts:
        if c.get("is_active", True):
            contact_names[c["account_id"]].add(norm(c["name"]))

    # Facilities we may still act on. An account already marked as a
    # duplicate, or already linked to its new owner's account, is settled:
    # it is never matched or proposed again.
    facilities = [a for a in accounts if not a["name"].endswith(S.PARENT_SUFFIX)]
    settled = [a for a in facilities if a["duplicate_of_account"] or a["chow_current_account"]]
    live = [a for a in facilities if a not in settled]

    outcomes, proposals, claimed = [], [], set()

    def record(outcome, name, account_id=None, slug=None, proposal=None, group=None, rank=0):
        outcomes.append({"outcome": outcome, "name": name,
                         "account_id": account_id, "slug": slug})
        if proposal:
            proposal["sort"] = [group or proposal["title"], rank, proposal["title"]]
            proposals.append(proposal)

    def evidence_for(loc, acct, how):
        lines = []
        if how == "address":
            lines.append(f"Street and zip match the website: CRM has {where(acct)}.")
        else:
            lines.append(f"Address does not match (CRM has {where(acct)}), so matched on "
                         "same city and name plus phone or administrator.")
        lines.append(f'Name similarity {similarity(loc["name"], acct["name"]):.0%} '
                     f'(CRM "{acct["name"]}", website "{loc["name"]}").')
        if phone_matches(loc, acct):
            lines.append(f'Phone matches the website: {loc["phone"]}.')
        else:
            lines.append(f'Phone differs: CRM {acct["phone"]}, website {loc["phone"]}. '
                         "Shown as evidence only, not changed.")
        if admin_matches(loc, acct, contact_names):
            lines.append(f'Website administrator {loc["administrator"]} is a contact on this account.')
        else:
            lines.append(f'Website administrator {loc["administrator"]} is not a contact on this account.')
        lines.append(f"Current parent: {parent_name(acct)}.")
        return lines

    # ---- 1. Every website location --------------------------------------
    for loc in locations:
        candidates = []
        for a in live:
            if a["account_id"] in claimed:
                continue
            if address_match(loc, a):
                candidates.append((a, "address"))
            elif fallback_match(loc, a, contact_names):
                candidates.append((a, "fallback"))

        if not candidates:
            record("new", loc["name"], slug=loc["slug"],
                   proposal=propose_new(loc, live, bell_id, parent_name))
            continue

        # Pick the survivor (see settings.py for the order).
        def rank(pair):
            a = pair[0]
            return (a["parent_id"] == bell_id,
                    phone_matches(loc, a) or admin_matches(loc, a, contact_names),
                    a["lifetime_revenue"] > 0,
                    parent_name(a) in S.PREFERRED_OLD_OWNERS)

        candidates.sort(key=lambda p: p[0]["account_id"])
        candidates.sort(key=rank, reverse=True)
        (acct, how), losers = candidates[0], candidates[1:]
        claimed.update(a["account_id"] for a, _ in candidates)

        survivor_why, judgment = "", False
        if losers:
            top, second = rank(candidates[0]), rank(candidates[1])
            rules = ["it is already under the Bellhaven parent",
                     "its phone or a contact matches the website",
                     "it has billing history",
                     f"its parent ({parent_name(acct)}) is a group the website says "
                     "joined Bellhaven as a whole"]
            first_diff = next((i for i in range(4) if top[i] != second[i]), None)
            judgment = first_diff is None or first_diff == 3
            if first_diff is None:
                survivor_why = ("Nothing separates the copies, so the lowest account id "
                                "was kept. Judgment call.")
            else:
                survivor_why = f"Kept {short(acct)} because {rules[first_diff]}."
                if judgment:
                    survivor_why += " That is weak evidence. Judgment call."

        evidence = evidence_for(loc, acct, how)
        if survivor_why:
            others = "; ".join(f"{short(a)} under {parent_name(a)}" for a, _ in losers)
            evidence.append(f"{len(candidates)} accounts match this location. {survivor_why} "
                            f"Other copies: {others}.")

        proposal = propose_for_survivor(loc, acct, evidence, bell_id, parent_name, judgment)
        record(proposal["kind"] if proposal else "no_change", loc["name"],
               account_id=acct["account_id"], slug=loc["slug"], proposal=proposal)

        for loser, loser_how in losers:
            p = propose_for_extra_copy(loc, loser, acct, bell_id, parent_name,
                                       survivor_why, judgment)
            # The survivor's own proposal, if it has one, must be approved first.
            p["after"] = proposal["title"] if proposal else None
            record(p["kind"], loser["name"], account_id=loser["account_id"], proposal=p,
                   group=loc["name"], rank=1)

    # ---- 2. Bellhaven accounts that no location claimed ------------------
    for a in live:
        if a["parent_id"] != bell_id or a["account_id"] in claimed:
            continue
        if a["status"] == S.DROPPED_STATUS:
            record("resolved", a["name"], account_id=a["account_id"])
            continue
        # A sign of a new owner: another live account at the same address
        # under a different parent company.
        new_owner = sorted(
            (b for b in live
             if b["account_id"] != a["account_id"]
             and b["parent_id"] not in ("", bell_id)
             and same_street(a["billing_street"], b["billing_street"])
             and a["billing_zip"] == b["billing_zip"]),
            key=lambda b: b["account_id"])
        p = propose_for_unlisted(a, new_owner, parent_name)
        record(p["kind"], a["name"], account_id=a["account_id"], proposal=p)

    # ---- 3. Bellhaven accounts settled on an earlier run -----------------
    for a in settled:
        if a["parent_id"] == bell_id:
            record("resolved", a["name"], account_id=a["account_id"])

    return outcomes, proposals


# --- Proposal rules -----------------------------------------------------
def propose_new(loc, live, bell_id, parent_name):
    body = new_account_body(loc, bell_id)
    # Show the reviewer the look-alikes that were turned down, and why.
    near = []
    for a in live:
        sim = similarity(loc["name"], a["name"])
        if sim >= 0.8 or a["billing_zip"] == loc["zip"]:
            near.append((sim, a))
    near.sort(key=lambda x: -x[0])
    evidence = [f'No CRM account at {loc["street"]}, {loc["city"]} {loc["state"]} {loc["zip"]}, '
                "and none with the same city, name and phone or administrator."]
    for sim, a in near[:4]:
        evidence.append(f"Looked at and turned down: {short(a)} at {where(a)}, under "
                        f"{parent_name(a)}. Name similarity {sim:.0%}, but the street does not "
                        "match. A name alone or a zip alone is never a match.")
    changes = [change(f, "", v) for f, v in body.items() if f != "parent_id"]
    changes.insert(1, change("parent", "", settings.BELLHAVEN_PARENT_NAME))
    return make_proposal(
        "new", loc["slug"], loc["name"],
        "On the Bellhaven website with no CRM account. Create one under the Bellhaven parent.",
        changes, evidence, {"type": "create", "body": body}, location=loc)


def propose_for_survivor(loc, acct, evidence, bell_id, parent_name, judgment):
    """The account that represents this location: fix it, link it, or leave it."""
    S = settings
    body, changes = {}, []

    def want(field, proposed, label=None, same=None):
        current = acct[field]
        equal = same(current, proposed) if same else current == proposed
        if not equal:
            body[field] = proposed
            changes.append(change(label or field, current, proposed))

    want("name", loc["name"], same=lambda a, b: a.strip() == b.strip())
    # "St" vs "Street" is not a difference worth a write.
    want("billing_street", loc["street"], same=lambda a, b: norm_street(a) == norm_street(b))
    want("billing_city", loc["city"], same=lambda a, b: norm(a) == norm(b))
    want("billing_state", loc["state"])
    want("billing_zip", loc["zip"])
    care = crm_care_types(loc)
    if care and acct["care_type"] not in care:
        want("care_type", care[0])

    wrong_parent = acct["parent_id"] != bell_id
    if wrong_parent:
        evidence.append(sop.explain(acct))

    if wrong_parent and sop.parent_change(acct) == "chow":
        # Old account stays exactly as it is, so none of the field fixes
        # above are applied to it. They go on the new account instead.
        new_body = new_account_body(loc, bell_id)
        return make_proposal(
            "chow", acct["account_id"], loc["name"],
            f"On the Bellhaven website but under {parent_name(acct)} in the CRM. It has revenue "
            "and open AR, so the old account is left untouched, a new account is created under "
            "Bellhaven, and the old one is linked to it.",
            [change("chow_current_account", acct["chow_current_account"],
                    f'new account "{loc["name"]}" under {S.BELLHAVEN_PARENT_NAME}'),
             change("everything else on this account", "unchanged", "unchanged")],
            evidence,
            {"type": "chow", "old_id": acct["account_id"], "correct_parent_id": bell_id,
             "link_to": None, "create_body": new_body},
            account=acct, location=loc, judgment_call=judgment)

    if wrong_parent:
        body["parent_id"] = bell_id
        changes.append(change("parent", parent_name(acct), S.BELLHAVEN_PARENT_NAME))

    if not changes:
        return None
    fields = ", ".join(c["field"].replace("billing_", "") for c in changes)
    return make_proposal(
        "fix", acct["account_id"], loc["name"],
        f"Matches a website community, but the CRM {fields} "
        f"{'is' if len(changes) == 1 else 'are'} out of date. Update to match the website.",
        changes, evidence, {"type": "update", "account_id": acct["account_id"], "body": body},
        account=acct, location=loc, judgment_call=judgment)


def propose_for_extra_copy(loc, loser, survivor, bell_id, parent_name, survivor_why, judgment):
    """A second account at the same address as the survivor."""
    S = settings
    evidence = [f"Same address as {short(survivor)}: {where(loser)}.",
                f"Current parent: {parent_name(loser)}.",
                survivor_why]
    if loser["parent_id"] != bell_id and sop.must_preserve(loser):
        # It belongs under a different parent and has billing history, so
        # the SOP applies: keep it, link it to the account that survives.
        evidence.append(sop.explain(loser))
        return make_proposal(
            "chow", loser["account_id"], loser["name"],
            f"Old-owner record for {loc['name']}. It has revenue and open AR, so it is left "
            "untouched and linked to the surviving account.",
            [change("chow_current_account", "", short(survivor)),
             change("everything else on this account", "unchanged", "unchanged")],
            evidence,
            {"type": "chow", "old_id": loser["account_id"], "correct_parent_id": bell_id,
             "link_to": survivor["account_id"], "create_body": None,
             "target": link_target(survivor, bell_id, S.BELLHAVEN_PARENT_NAME,
                                   loc["street"], loc["zip"])},
            account=loser, location=loc, judgment_call=judgment)

    if sop.must_preserve(loser):
        evidence.append("This copy has revenue and open AR. Check with billing before "
                        "making it Inactive.")
        judgment = True
    return make_proposal(
        "duplicate", loser["account_id"], loser["name"],
        f"Second CRM account for {loc['name']} at the same address. Mark it as a duplicate "
        f"of {short(survivor)}.",
        [change("duplicate_of_account", "", short(survivor)),
         change("status", loser["status"], S.DUPLICATE_STATUS)],
        evidence,
        {"type": "update", "account_id": loser["account_id"],
         "body": {"duplicate_of_account": survivor["account_id"], "status": S.DUPLICATE_STATUS},
         "target": link_target(survivor, bell_id, S.BELLHAVEN_PARENT_NAME,
                                   loc["street"], loc["zip"])},
        account=loser, location=loc, judgment_call=judgment)


def propose_for_unlisted(acct, new_owner, parent_name):
    """A Bellhaven account that is not on the website any more."""
    S = settings
    evidence = [f"Under the Bellhaven parent, but no website community is at {where(acct)} "
                "or shares its city, name and phone or administrator."]
    if not new_owner:
        evidence.append("No other account at this address, so there is no sign of a new owner. "
                        "Missing from the website does not prove a sale.")
        return make_proposal(
            "dropped", acct["account_id"], acct["name"],
            "Under Bellhaven but no longer on the website, and no sign of a new owner. "
            f"Flag it {S.DROPPED_STATUS} with a note. No parent is guessed.",
            [change("status", acct["status"], S.DROPPED_STATUS),
             change("note", acct["note"], S.DROPPED_NOTE)],
            evidence,
            {"type": "update", "account_id": acct["account_id"],
             "body": {"status": S.DROPPED_STATUS, "note": S.DROPPED_NOTE}},
            account=acct)

    target = new_owner[0]
    evidence.append(f"Sign of a new owner: {short(target)} is at the same address under "
                    f"{parent_name(target)}.")
    evidence.append(sop.explain(acct))
    if sop.parent_change(acct) == "chow":
        return make_proposal(
            "chow", acct["account_id"], acct["name"],
            f"No longer on the Bellhaven website, and {parent_name(target)} has an account at "
            "the same address. It has revenue and open AR, so it is left untouched and linked "
            "to that existing account. No new account is created.",
            [change("chow_current_account", acct["chow_current_account"], short(target)),
             change("everything else on this account", "unchanged", "unchanged")],
            evidence,
            {"type": "chow", "old_id": acct["account_id"],
             "correct_parent_id": target["parent_id"],
             "link_to": target["account_id"], "create_body": None,
             "target": link_target(target, target["parent_id"], parent_name(target), acct["billing_street"],
                                   acct["billing_zip"])},
            account=acct)

    # No billing history to protect. Re-parenting would leave two accounts
    # for one building under the new owner, so mark this one a duplicate.
    return make_proposal(
        "duplicate", acct["account_id"], acct["name"],
        f"No longer on the Bellhaven website, and {parent_name(target)} already has an account "
        f"at the same address. Mark this one as a duplicate of {short(target)}.",
        [change("duplicate_of_account", "", short(target)),
         change("status", acct["status"], S.DUPLICATE_STATUS)],
        evidence,
        {"type": "update", "account_id": acct["account_id"],
         "body": {"duplicate_of_account": target["account_id"], "status": S.DUPLICATE_STATUS},
         "target": link_target(target, target["parent_id"], parent_name(target), acct["billing_street"],
                               acct["billing_zip"])},
        account=acct)
