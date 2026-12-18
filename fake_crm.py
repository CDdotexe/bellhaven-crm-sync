"""A stand-in CRM that lives in memory, with the same methods as crm.Crm.

Used by the tests and by rehearse.py, so the whole approve-and-write path
can be exercised without ever writing to the real CRM.
"""
import copy

from crm import CrmError

BLANK = {"name": "", "parent_id": "", "billing_street": "", "billing_city": "",
         "billing_state": "", "billing_zip": "", "care_type": "", "status": "Active",
         "phone": "", "lifetime_revenue": 0, "outstanding_ar": 0,
         "chow_current_account": "", "duplicate_of_account": "", "note": ""}


class FakeCrm:
    def __init__(self, accounts, contacts=()):
        self.accounts = {a["account_id"]: copy.deepcopy(a) for a in accounts}
        self.contacts = list(contacts)
        self.writes = []            # every write, in order, for tests to inspect
        self.fail_updates = 0       # make the next N updates fail (API down)
        self.ignored_fields = set() # fields the "server" silently drops
        self.lose_replies = 0       # next N updates are saved, then the reply is lost
        self.reply_without_id = False  # create works but the reply has no account id
        self._clock = 0

    def _stamp(self, acct):
        self._clock += 1
        acct["updated_at"] = f"fake-{self._clock}"
        parent = self.accounts.get(acct.get("parent_id"))
        acct["parent_name"] = parent["name"] if parent else ""

    # --- reads ----------------------------------------------------------
    def list_accounts(self, **filters):
        return [copy.deepcopy(a) for a in self.accounts.values()
                if all(a.get(k) == v for k, v in filters.items())]

    def get_account(self, account_id):
        if account_id not in self.accounts:
            raise CrmError(f"GET /accounts/{account_id} returned HTTP 404")
        return copy.deepcopy(self.accounts[account_id])

    def list_contacts(self):
        return copy.deepcopy(self.contacts)

    # --- writes ---------------------------------------------------------
    def create_account(self, body):
        account_id = f"001NEW{len(self.accounts):04d}"
        acct = {"account_id": account_id, **BLANK,
                **{k: v for k, v in body.items() if k not in self.ignored_fields},
                "created_by_candidate": True}
        self._stamp(acct)
        self.accounts[account_id] = acct
        self.writes.append(("create", account_id, dict(body)))
        return {"ok": True} if self.reply_without_id else copy.deepcopy(acct)

    def update_account(self, account_id, body):
        if self.fail_updates:
            self.fail_updates -= 1
            raise CrmError(f"PATCH /accounts/{account_id} returned HTTP 500")
        acct = self.accounts[account_id]
        acct.update({k: v for k, v in body.items() if k not in self.ignored_fields})
        self._stamp(acct)
        self.writes.append(("update", account_id, dict(body)))
        if self.lose_replies:
            self.lose_replies -= 1
            raise CrmError(f"PATCH /accounts/{account_id} timed out")
        return copy.deepcopy(acct)
