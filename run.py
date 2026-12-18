"""The daily run: read the website, read the CRM, queue proposals.

It never writes to the CRM. Writes only happen when someone clicks
Approve in the review app (app.py).

    python run.py
"""
import os
import sys
from collections import Counter

import matcher
import scraper
import settings
from crm import Crm, CrmError, load_env
from store import Store


def run_once(site_url, crm, store, fetch=scraper.http_fetch):
    """One pass. Returns a summary dict; on any failure nothing is queued."""
    try:
        locations = scraper.scrape(site_url, fetch)
        accounts, contacts = crm.list_accounts(), crm.list_contacts()
        outcomes, proposals = matcher.match(locations, accounts, contacts)
    except (scraper.ScrapeError, CrmError, matcher.MatchError) as e:
        return {"ok": False, "error": str(e)}
    added = store.sync(proposals)
    return {"ok": True, "locations": len(locations), "accounts": len(accounts),
            "outcomes": dict(Counter(o["outcome"] for o in outcomes)),
            "proposals_found": len(proposals), "new_in_queue": added,
            "queue": store.counts()}


if __name__ == "__main__":
    load_env()
    summary = run_once(os.environ["SITE_URL"], Crm.from_env(), Store(settings.DB_PATH))
    if not summary["ok"]:
        print(f"RUN STOPPED, nothing proposed: {summary['error']}")
        sys.exit(1)
    print(f"Website communities: {summary['locations']}   CRM accounts: {summary['accounts']}")
    print("Outcomes:", ", ".join(f"{k} {v}" for k, v in sorted(summary["outcomes"].items())))
    print(f"Proposals this run: {summary['proposals_found']}   new in the queue: {summary['new_in_queue']}")
    print("Queue now:", ", ".join(f"{k} {v}" for k, v in sorted(summary["queue"].items())))
