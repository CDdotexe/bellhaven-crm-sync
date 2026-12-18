"""Carry out one approved proposal. This is the only caller of CRM writes.

Before writing: re-read the account. If someone else changed it since the
proposal was made, write nothing and flag it. If the proposal points at
another account (a duplicate's survivor, a new owner's account), re-read
that one too and refuse to link to it unless it is still fit.
After writing: read it back and report, field by field, what landed. The
API docs do not describe request bodies, so this is also how we find out
if the server ignored a field.
A retry finishes what an earlier attempt started. It never repeats a
create and never treats our own earlier write as someone else's edit.
"""
from crm import CrmError
from matcher import same_street

# updated_at moves on every write and parent_name just follows parent_id.
IGNORE_WHEN_COMPARING = {"updated_at", "parent_name"}


def differences(before, after):
    return sorted(k for k in before
                  if k not in IGNORE_WHEN_COMPARING and before.get(k) != after.get(k))


def find_existing(crm, body):
    """An account already at this address under this parent, if any."""
    for a in sorted(crm.list_accounts(parent_id=body["parent_id"]), key=lambda a: a["account_id"]):
        if (a["billing_zip"] == body["billing_zip"]
                and same_street(a["billing_street"], body["billing_street"])
                and not a["duplicate_of_account"] and not a["chow_current_account"]):
            return a
    return None


def read_back(crm, account_id, wanted, checks):
    fresh = crm.get_account(account_id)
    for field, value in wanted.items():
        checks.append({"account_id": account_id, "field": field, "wanted": value,
                       "got": fresh.get(field), "landed": fresh.get(field) == value})
    return fresh


def target_problems(crm, target):
    """Why we must not point at this account right now (empty list = fine)."""
    t = crm.get_account(target["account_id"])
    problems = []
    if t["status"] == "Inactive":
        problems.append("is Inactive")
    if t["duplicate_of_account"]:
        problems.append("is itself marked as a duplicate")
    if t["chow_current_account"]:
        problems.append("is already linked to another account")
    if not (t["billing_zip"] == target["zip"] and same_street(t["billing_street"], target["street"])):
        problems.append("is not at the expected address")
    if t["parent_id"] != target["parent_id"]:
        problems.append(f"is not under {target['parent_name']}")
    return problems


def ensure_created(crm, body, progress, save, checks):
    """Return the id of the account this proposal creates, creating it at most once.

    The id is saved the moment the account exists, so a retry finishes that
    account (fills in fields that did not land) and never makes another.
    """
    account_id = progress.get("created_id")
    if account_id:
        fresh = crm.get_account(account_id)
        missing = {f: v for f, v in body.items() if fresh.get(f) != v}
        if missing:
            crm.update_account(account_id, missing)
    else:
        existing = find_existing(crm, body)
        if existing:
            # Already there (an earlier attempt of ours, or a second click).
            account_id = existing["account_id"]
        elif progress.get("create_sent"):
            # An earlier create got through but we never learned its id.
            raise CrmError("an earlier attempt created an account but the CRM's reply had no "
                           f"id. Find \"{body['name']}\" in the CRM before trying again")
        else:
            reply = crm.create_account(body)
            account_id = reply.get("account_id") or (reply.get("data") or {}).get("account_id")
            if not account_id:
                progress["create_sent"] = True      # never send this create a second time
                save()
                raise CrmError("the account was created but the CRM's reply had no id")
        progress["created_id"] = account_id         # ours from now on: a retry finishes it
        save()
    read_back(crm, account_id, body, checks)
    return account_id


def apply(proposal, crm, progress=None, save=lambda: None):
    """Returns {"status": approved|failed|stale|pending, "message": ..., "checks": [...]}.

    progress is a small dict kept with the proposal between attempts
    (ids of accounts we created or linked to); save() stores it.
    """
    progress = {} if progress is None else progress
    action, snapshot, checks = proposal["action"], proposal["snapshot"], []
    try:
        # What we intend to put on the account the proposal is about.
        if action["type"] == "update":
            wanted = action["body"]
        elif action["type"] == "chow":
            wanted = {"chow_current_account": action["link_to"] or progress.get("target_id")}
        else:
            wanted = {}

        # 1. Has someone else changed the account since we proposed this?
        #    A field that already holds what we want is our own earlier write.
        fresh = None
        if snapshot:
            fresh = crm.get_account(snapshot["account_id"])
            changed = [f for f in differences(snapshot, fresh) if fresh.get(f) != wanted.get(f)]
            if changed:
                return {"status": "stale", "checks": [],
                        "message": "Not written. The account changed after this proposal was "
                                   f"made ({', '.join(changed)}). Run the pipeline again."}

        # 2. Is the account we would point at still fit to point at?
        target = action.get("target")
        if target:
            problems = target_problems(crm, target)
            if problems:
                return {"status": "pending", "checks": [],
                        "message": f"Not written. This would point at {target['name']} "
                                   f"({target['account_id']}), but that account "
                                   f"{' and '.join(problems)}. Approve the proposal for that "
                                   "account first, then approve this one. If it has none, run "
                                   "the pipeline again."}

        # 3. Write only what is not there yet, then read back.
        if action["type"] == "update":
            missing = {f: v for f, v in wanted.items() if fresh.get(f) != v}
            if missing:
                crm.update_account(action["account_id"], missing)
            read_back(crm, action["account_id"], wanted, checks)

        elif action["type"] == "create":
            ensure_created(crm, action["body"], progress, save, checks)

        elif action["type"] == "chow":
            # Write 1 (only if needed): the account under the correct parent.
            target_id = action["link_to"]
            if not target_id:
                target_id = ensure_created(crm, action["create_body"], progress, save, checks)
                if not all(c["landed"] for c in checks):
                    missed = ", ".join(c["field"] for c in checks if not c["landed"])
                    return {"status": "failed", "checks": checks,
                            "message": f"The new account did not save correctly ({missed}), so "
                                       "the old account was not linked. Retry to finish it."}
            progress["target_id"] = target_id
            save()
            # Write 2: link the old account. Nothing else on it may change.
            old_id = action["old_id"]
            if fresh["chow_current_account"] != target_id:
                crm.update_account(old_id, {"chow_current_account": target_id})
            after = read_back(crm, old_id, {"chow_current_account": target_id}, checks)
            touched = [f for f in differences(snapshot, after) if f != "chow_current_account"]
            checks.append({"account_id": old_id, "field": "everything else", "wanted": "unchanged",
                           "got": "changed: " + ", ".join(touched) if touched else "unchanged",
                           "landed": not touched})
    except CrmError as e:
        return {"status": "failed", "checks": checks,
                "message": f"The CRM call failed: {e}. Retry to finish; it will not create a "
                           "second account."}

    if all(c["landed"] for c in checks):
        return {"status": "approved", "checks": checks, "message": "Written and confirmed in the CRM."}
    missed = ", ".join(c["field"] for c in checks if not c["landed"])
    return {"status": "failed", "checks": checks,
            "message": f"Written, but the CRM did not keep: {missed}. Retry to finish it."}


def approve(store, crm, proposal_id):
    """What the Approve button does. Returns the result, or None if not open."""
    row = store.get(proposal_id)
    # Only something still open can be written. "failed" may be retried.
    if not row or row["status"] not in ("pending", "failed"):
        return None
    progress = row["progress"] or {}
    result = apply(row["payload"], crm, progress,
                   save=lambda: store.save_progress(proposal_id, progress))
    store.decide(proposal_id, result["status"], result)
    return result
