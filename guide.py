"""Plain-English help shown on each card in the review app.

For one proposal: the yes/no question being asked, the review checklist
answered step by step, the evidence sorted by how much it counts, and a
suggested answer with a confidence level. The suggestion comes from plain
rules. It changes nothing: the reviewer still has to click.
"""
import re

import settings
from matcher import address_match, similarity

FIELD_LABELS = {
    "name": "Name", "parent": "Owner (parent)", "billing_street": "Street",
    "billing_city": "City", "billing_state": "State", "billing_zip": "Zip",
    "care_type": "Care type", "phone": "Phone", "status": "Status", "note": "Note",
    "duplicate_of_account": "Duplicate of", "chow_current_account": "Link to current account",
    "everything else on this account": "Everything else",
}
OWNER = settings.BELLHAVEN_PARENT_NAME.replace(" " + settings.PARENT_SUFFIX, "")


def company(name):
    return name.replace(" " + settings.PARENT_SUFFIX, "")


def question(p):
    """Returns (question, what Approve does, what Reject does)."""
    by_field = {c["field"]: c for c in p["changes"]}
    leave = "Leave the CRM as it is."

    if p["kind"] == "new":
        return (f"Should this building be added to the CRM under {OWNER}?",
                "Yes. Create the account with the details shown.",
                "No. Don't add it. It may already be in the CRM as a different account.")
    if p["kind"] == "duplicate":
        return (f'Is this an extra copy of {by_field["duplicate_of_account"]["proposed"]}?',
                f"Yes. Mark this copy {settings.DUPLICATE_STATUS} and point it to the one we keep.",
                "No. Leave both accounts as they are.")
    if p["kind"] == "dropped":
        return (f"Should someone check whether {OWNER} still runs this building?",
                f'Yes. Mark it "{settings.DROPPED_STATUS}" with a note. The owner does not change.',
                "No. Leave it as it is, with no flag.")
    if p["kind"] == "chow":
        if p["action"]["link_to"]:
            return (f'Should this old account point to {by_field["chow_current_account"]["proposed"]}?',
                    "Yes. Add the link. Nothing else on the old account changes.", leave)
        return (f"Should this building get a new account under {OWNER}, with the old one kept for billing?",
                "Yes. Create the new account and link the old one to it.", leave)

    # A fix: name the most important change first.
    if "parent" in by_field:
        now = by_field["parent"]["current"]
        others = [FIELD_LABELS.get(f, f).lower() for f in by_field if f != "parent"]
        also = f' Also update the {" and ".join(others)}.' if others else ""
        ask = (f"The CRM lists no owner. Should it be {OWNER}?" if now == "(no parent)"
               else f"Should the owner change from {company(now)} to {OWNER}?")
        return ask, f"Yes. Change the owner.{also}", leave
    if "name" in by_field:
        return (f'Is "{by_field["name"]["proposed"]}" the current name of this building?',
                "Yes. Update the account to match the website.", leave)
    first = p["changes"][0]
    label = FIELD_LABELS.get(first["field"], first["field"]).lower()
    return (f'Should the {label} change from {first["current"] or "(empty)"} to {first["proposed"]}?',
            "Yes. Update the account to match the website.", leave)


def unpaid_and_revenue(p):
    return f'${p["revenue"]:,.0f} past revenue, ${p["ar"]:,.0f} unpaid'


def evidence_text(p):
    return " ".join(line for line in p["evidence"] if line)


def support(p):
    """Which of the supporting clues agree: administrator, phone."""
    text = evidence_text(p)
    return [word for word, sign in (("administrator", "is a contact on this account"),
                                    ("phone", "Phone matches the website")) if sign in text]


def lookalikes(p):
    """Similar accounts the matcher turned down, as 'name, address'."""
    found = []
    for line in p["evidence"]:
        m = re.match(r"Looked at and turned down: (.+?) \(\w+\) at (.+?), under ", line or "")
        if m:
            found.append(f"{m.group(1)}, {m.group(2)}")
    return found


def changes_po_box(p):
    return any(c["field"] == "billing_street" and
               c["current"].lower().replace(".", "").startswith("po box") for c in p["changes"])


def steps(p):
    """The review checklist, answered for this proposal: [(step, answer, tone)].

    Tone is good, warn (the reviewer should be able to explain it) or info.
    """
    kind, out = p["kind"], []
    if kind == "new":
        out.append(("Already in the CRM?", "No account at this address.", "good"))
        near = lookalikes(p)
        if near:
            more = f" (and {len(near) - 1} more below)" if len(near) > 1 else ""
            out.append(("Could it be a similar account?",
                        f"Closest is {near[0]}. The address is different{more}.", "warn"))
        return out
    if kind == "dropped":
        return [("On the website?", "No.", "warn"),
                ("Any sign of a new owner?", "No. So the owner is not changed.", "info"),
                ("What would change?", "Only a flag and a note asking someone to check.", "good")]
    if kind == "duplicate":
        kept = next((e for e in p["evidence"] if e and e.startswith("Kept ")), "")
        out.append(("Same building?", "Yes. Both accounts have the same address.", "good"))
        if p["location"] is None:
            out.append(("On the website?", "No. Another company has the other account.", "warn"))
        elif kept:
            out.append(("Keeping the right one?", kept, "warn" if p["judgment_call"] else "good"))
        both = p["revenue"] > 0 and p["ar"] > 0
        out.append(("Money on the extra copy?", unpaid_and_revenue(p) + ".", "warn" if both else "good"))
        return out

    # Fixes and changes of ownership
    owner = next((c for c in p["changes"] if c["field"] == "parent"), None)
    if p["location"] is None:
        out.append(("On the website?", f"No. It is still under {OWNER} in the CRM.", "warn"))
        out.append(("Sign of a new owner?", "Yes. Another company has an account at this address. "
                    "That suggests a sale but does not prove it.", "warn"))
    else:
        also = support(p)
        extra = f' The {" and ".join(also)} also match{"es" if len(also) == 1 else ""}.' if also else ""
        if address_match(p["location"], p["snapshot"]):
            out.append(("Same building?", "Yes. The address matches the website." + extra, "good"))
        else:
            out.append(("Same building?", "Yes. The address differs, but the city and name match." + extra,
                        "warn"))
        if owner:
            now = "no owner" if owner["current"] == "(no parent)" else company(owner["current"])
            out.append(("Owner changing?", f"Yes. From {now} to {OWNER}, which lists it on its website.", "info"))
        elif kind == "chow":
            out.append(("Owner changing?", f"Yes, to {OWNER}, which lists it on its website.", "info"))
        else:
            out.append(("Owner changing?", "No. So the unpaid bill rule does not apply.", "good"))
    if kind == "chow":
        out.append(("Past revenue and an unpaid bill?", f"Both. {unpaid_and_revenue(p)}. "
                    "The old account stays as it is and only gets a link.", "warn"))
    elif owner:
        out.append(("Past revenue and an unpaid bill?", f"Not both. {unpaid_and_revenue(p)}. "
                    "The owner can be changed directly.", "good"))
    if changes_po_box(p):
        out.append(("Could the CRM already be right?",
                    "Maybe. This is a billing address, and a PO Box can be a real one.", "warn"))
    return out


def suggest(p):
    """(answer, confidence, why). Rules only, and only a suggestion.

    Confidence: High, Medium, or Judgment call when the evidence cannot settle it.
    """
    kind, acct, loc = p["kind"], p["snapshot"], p["location"]
    if changes_po_box(p):
        return ("Reject", "Judgment call",
                "It is the right building, but the website only shows where the building is. "
                "It does not show that the billing address is wrong.")
    if kind == "chow" and loc is None:
        return ("Approve", "Judgment call",
                "Two owners at one address suggests a sale but does not prove it. The old account is "
                "kept as it is, and no extra account is made.")
    if p["judgment_call"]:
        return ("Approve", "Judgment call",
                "The accounts are for the same building, but little separates them, so which one to "
                "keep is a close call.")
    if kind == "new":
        here = f'{loc["state"]} {loc["zip"]}'
        if any(near.endswith(here) for near in lookalikes(p)):
            return ("Approve", "Medium", "Nothing is at this address, but a similar account shares the "
                    "zip. Check that the street really is different.")
        return ("Approve", "High", "It is on the website and no account has this address.")
    if kind == "dropped":
        return ("Approve", "High", "It really is missing from the website, and this only asks someone to check.")
    if kind == "duplicate":
        if loc and similarity(loc["name"], acct["name"]) >= settings.FALLBACK_NAME_MIN:
            return ("Approve", "High", "Same address and same name.")
        return ("Approve", "Medium", "Same address, but a different name. It looks like the old owner's copy.")
    if kind == "chow":
        return ("Approve", "High", "Same building, new owner, and the unpaid bill stays where billing can find it.")
    if any(c["field"] == "parent" for c in p["changes"]):
        return ("Approve", "High", "Same building, listed by the new owner, and the unpaid bill rule does not stop it.")
    if support(p) or similarity(loc["name"], acct["name"]) >= 0.8:
        return ("Approve", "High", "Same building, and the website shows the current details.")
    return ("Approve", "Medium", "The address matches, but the name is very different and no phone or "
            "administrator backs it up.")


def find(account):
    """How to look up 'Name (id)' in the CRM browser, which searches by name."""
    name, _, account_id = account.rpartition(" (")
    return f'In the CRM, search the account name "{name}" and open the one whose id ends in {account_id.rstrip(")")[-5:]}.'


def verify(p):
    """What the reviewer should check before clicking: (checks, if they fail).

    Every check names the actual values, so it can be done by eye.
    """
    kind, acct, loc, by_field = p["kind"], p["snapshot"], p["location"], {c["field"]: c for c in p["changes"]}
    site = f'{loc["street"]}, {loc["city"]} {loc["state"]} {loc["zip"]}' if loc else ""
    crm = (f'{acct["billing_street"]}, {acct["billing_city"]} {acct["billing_state"]} {acct["billing_zip"]}'
           if acct else "")
    same = (f"Compare the addresses. Website: {site}. CRM: {crm}. They should be the same place "
            '("St" and "Street" count as the same).')
    both = f'Check the money: {unpaid_and_revenue(p)}. ' if acct else ""
    stop = "If any of these is not true, reject it. If you can't tell, leave it and ask."

    if kind == "new":
        checks = [f'In the CRM, type "{loc["city"]}" in the City box. No account there should be at {loc["street"]}.']
        near = lookalikes(p)
        if near:
            checks.append(f"Compare the closest account, {near[0]}, with {site}. They should be different places.")
        else:
            checks.append(f"Open the website page. The address should be {site}.")
        return checks, stop
    if kind == "dropped":
        return [f'Look for {acct["billing_city"]} in the website\'s community list and the home page notice. '
                "It should not be there.",
                "Check that only the status and note change. The owner should stay the same."], stop
    if kind == "duplicate":
        kept = by_field["duplicate_of_account"]["proposed"]
        checks = [f"{find(kept)} Its address should be the same place as this copy's: {crm}.",
                  f"{both}This copy should not have both."]
        if p["judgment_call"]:
            checks.append("Decide whether you agree with which account is kept. The evidence is thin, so be ready to explain it.")
            stop = "If you would keep a different account, reject all the proposals for this building."
        elif loc:
            checks.append("Check the reason it gives for keeping the other account. It should make sense to you.")
        return checks, stop
    if kind == "chow" and loc is None:
        target = by_field["chow_current_account"]["proposed"]
        return [f'Look for {acct["billing_city"]} in the website\'s community list and the home page notice. It should not be there.',
                f"{find(target)} Its address should be {crm}.",
                f"{both}Both should be above $0.",
                "Decide whether a shared address is enough for you. Nothing here proves the sale."], \
            "If you want proof of the sale first, leave it and ask."
    if kind == "chow":
        return [same, f"{both}Both should be above $0.",
                'Check that "Everything else" says unchanged. The old account should only get a link.'], stop
    if changes_po_box(p):
        return ["Ask whether the website shows where bills should be mailed. It only shows where the building is.",
                "In a real job, ask billing which address they use."], \
            "If billing confirms the PO Box is old, reopen this and approve it."
    if "parent" in by_field:
        checks = [same, f"Open the website page. {OWNER} should list this building.",
                  f"{both}They should not both be above $0."]
        if p["judgment_call"]:
            checks.append("Decide whether this is the right account to keep. Other accounts share this address.")
            stop = "If you would keep a different account, reject all the proposals for this building."
        return checks, stop
    if "name" in by_field:
        return [same, f'Open the website page. The name should be exactly "{by_field["name"]["proposed"]}".'], stop
    what = ", ".join(FIELD_LABELS.get(f, f).lower() for f in by_field)
    return [f"Open the website page and check the {what} against the table above.",
            "Check that the name matches, and that the phone or administrator does too."], stop


# How much each kind of evidence counts. First match wins.
LEVELS = ["Decides it", "Backs it up", "Weak clue"]
EVIDENCE_LEVEL = [
    ("Phone differs", 2), ("is not a contact on this account", 2),
    ("Phone matches", 1), ("is a contact on this account", 1),
    ("Name similarity", 1), ("Current parent", 1),
]


def evidence_groups(p):
    """The evidence sorted by how much it counts: [(level, [lines])]."""
    groups = [[], [], []]
    for line in p["evidence"]:
        if not line:
            continue
        # A turned-down account mentions its name similarity too, but it decides the case.
        level = 0 if line.startswith("Looked at") else next(
            (n for sign, n in EVIDENCE_LEVEL if sign in line), 0)
        groups[level].append(line)
    return [(name, lines) for name, lines in zip(LEVELS, groups) if lines]
