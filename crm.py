"""The only code that talks to the CRM API.

Reads (GET) are used by the daily run. Writes (POST, PATCH) are called
from one place only: writer.apply(), which runs when a person clicks
Approve in the review app.
"""
import os

import requests


class CrmError(Exception):
    pass


def load_env(path=".env"):
    """Put KEY=value lines from .env into the environment (no extra library)."""
    if not os.path.exists(path):
        return
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


class Crm:
    def __init__(self, base, token):
        self.base = base.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}

    @classmethod
    def from_env(cls):
        load_env()
        return cls(os.environ["CRM_BASE"], os.environ["CRM_TOKEN"])

    def _call(self, method, path, **kw):
        try:
            r = requests.request(method, self.base + path, headers=self.headers,
                                 timeout=20, **kw)
        except requests.RequestException as e:
            raise CrmError(f"{method} {path} failed: {e}")
        if r.status_code >= 400:
            raise CrmError(f"{method} {path} returned HTTP {r.status_code}: {r.text[:300]}")
        return r.json()

    def _all_pages(self, path, filters, id_field):
        """Every row of a paged list, or CrmError if the list is incomplete.

        A short list must never reach the matcher: missing accounts would
        look like "no CRM account yet" and be proposed as new ones.
        """
        rows, page, total = [], 1, None
        while True:
            d = self._call("GET", path, params={**filters, "page": page, "page_size": 100})
            total = d["total"]
            rows += d["data"]
            if not d["data"] or len(rows) >= total:
                break
            page += 1
        unique = {r[id_field] for r in rows}
        if len(unique) != total or len(rows) != total:
            raise CrmError(f"GET {path} is incomplete: the CRM reports {total} rows but "
                           f"{len(rows)} came back ({len(unique)} unique ids)")
        return rows

    # --- reads ----------------------------------------------------------
    def list_accounts(self, **filters):
        return self._all_pages("/accounts", filters, "account_id")

    def get_account(self, account_id):
        return self._call("GET", f"/accounts/{account_id}")

    def list_contacts(self):
        return self._all_pages("/contacts", {}, "contact_id")

    # --- writes (only ever called by writer.apply) ----------------------
    def create_account(self, body):
        return self._call("POST", "/accounts", json=body)

    def update_account(self, account_id, body):
        return self._call("PATCH", f"/accounts/{account_id}", json=body)
