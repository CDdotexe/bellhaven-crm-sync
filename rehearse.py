"""Dress rehearsal: the real website and real CRM data, but a fake CRM.

Reads the live site and CRM (GET only), copies the accounts into an
in-memory fake, approves every proposal there, and runs again. It shows
what the CRM would look like afterwards and proves the second run is
empty, without writing anything to the real CRM.

    python rehearse.py
"""
import os
from collections import Counter

import scraper
import writer
from crm import Crm, load_env
from fake_crm import FakeCrm
from run import run_once
from store import Store

if __name__ == "__main__":
    load_env()
    real = Crm.from_env()
    fake = FakeCrm(real.list_accounts(), real.list_contacts())
    store = Store(":memory:")
    site = os.environ["SITE_URL"]

    # Fetch each page once and reuse it for both runs.
    cache = {}
    def fetch(url):
        if url not in cache:
            cache[url] = scraper.http_fetch(url)
        return cache[url]

    first = run_once(site, fake, store, fetch)
    print("Run 1:", first)
    # Approve in the order the app shows them: each survivor before the
    # copies that point at it. (The other way round is refused.)
    results = Counter()
    for p in store.list(status=["pending"]):
        result = writer.approve(store, fake, p["id"])
        results[result["status"]] += 1
        if result["status"] != "approved":
            print("  NOT approved:", p["title"], "-", result["message"])
    print("Approved on the fake CRM:", dict(results))
    print("Writes made to the fake:", dict(Counter(w[0] for w in fake.writes)))
    second = run_once(site, fake, store, fetch)
    print("Run 2:", second)
    ok = second["ok"] and second["proposals_found"] == 0 and set(results) == {"approved"}
    print("PASS: every proposal landed and the second run proposed nothing" if ok
          else "FAIL: see above")
