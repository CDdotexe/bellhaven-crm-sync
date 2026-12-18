"""End to end against the fake CRM: run, decide, write, run again."""
import pytest

import settings
import writer
from fake_crm import FakeCrm
from run import run_once
from store import Store
from tests.helpers import BELL, CEDAR, HARBOR, MILL, SITE, acct, fake_site, loc, parents


def world():
    """A small CRM and website with one of every kind of problem."""
    locations = [
        loc("Bellhaven of Akron"),                                               # fine
        loc("Bellhaven of Chagrin Falls", street="150 River St", zip_="44022"),   # old name
        loc("Bellhaven of Marietta", street="805 Colegate Dr", zip_="45750"),     # change of ownership
        loc("Bellhaven of Batavia", street="2000 Hospital Dr", zip_="45103"),     # no account
        loc("Bellhaven of Owosso", street="1120 W Main St", zip_="48867",
            phone="(734) 503-1363"),                                              # two copies
    ]
    accounts = parents() + [
        acct("001AKRON", "Bellhaven of Akron"),
        acct("001CHAG", "Riverbend Manor Care Center", street="150 River St", zip_="44022"),
        acct("001MARI", "Bellhaven of Marietta", parent_id=CEDAR, street="805 Colegate Drive",
             zip_="45750", revenue=51250, ar=3800),
        acct("001OWO1", "Bellhaven of Owosso", street="1120 W Main St", zip_="48867",
             phone="(734) 503-1363"),
        acct("001OWO2", "Bellhaven of Owosso", street="1120 West Main Street", zip_="48867"),
        acct("001ALLI", "Bellhaven Care Center of Alliance", street="1785 Freshley Ave", zip_="44601"),
        acct("001SAND", "Bellhaven of Sandusky", street="2715 Columbus Ave", zip_="44870",
             revenue=130000, ar=5200),
        acct("001MILL1", "Millstone Care of Sandusky", parent_id=MILL, street="2715 Columbus Ave",
             zip_="44870"),
    ]
    return locations, FakeCrm(accounts)


@pytest.fixture
def env(tmp_path):
    locations, crm = world()
    store = Store(str(tmp_path / "decisions.db"))
    return locations, crm, store


def run(env, locations=None):
    locs, crm, store = env
    return run_once(SITE, crm, store, fake_site(locations or locs))


def decide(env, proposal, approve=True):
    """What the review app does when a button is clicked."""
    _, crm, store = env
    if not approve:
        store.decide(proposal["id"], "rejected")
        return None
    result = writer.approve(store, crm, proposal["id"])
    return result


def pending(env, kind=None):
    return env[2].list(status=["pending"], kind=kind)


def test_the_daily_run_never_writes(env):
    summary = run(env)
    assert summary["ok"] and env[1].writes == []
    # Akron and the surviving Owosso copy need nothing.
    assert summary["outcomes"] == {"no_change": 2, "fix": 1, "chow": 2, "new": 1,
                                   "duplicate": 1, "dropped": 1}
    assert summary["new_in_queue"] == 6


def test_second_run_proposes_nothing(env):
    run(env)
    assert run(env)["new_in_queue"] == 0
    assert len(pending(env)) == 6          # still one row each, not twelve


def test_approve_everything_then_run_again_proposes_nothing(env):
    run(env)
    for p in pending(env):
        assert decide(env, p)["status"] == "approved", p["title"]
    again = run(env)
    assert again["new_in_queue"] == 0 and again["proposals_found"] == 0
    assert pending(env) == []


def test_rejected_proposals_stay_rejected_until_the_facts_change(env):
    run(env)
    name_fix = pending(env, "fix")[0]
    decide(env, name_fix, approve=False)
    assert run(env)["new_in_queue"] == 0 and pending(env, "fix") == []

    # The website renames the community again: new facts, so it comes back.
    locations = [dict(l) for l in env[0]]
    locations[1]["name"] = "Bellhaven Riverside of Chagrin Falls"
    assert run(env, locations)["new_in_queue"] == 1
    assert pending(env, "fix")[0]["payload"]["action"]["body"]["name"].startswith("Bellhaven Riverside")


def test_change_of_ownership_leaves_the_old_account_alone(env):
    _, crm, _ = env
    run(env)
    before = crm.get_account("001MARI")
    chow = next(p for p in pending(env, "chow") if p["payload"]["subject"] == "001MARI")
    result = decide(env, chow)
    assert result["status"] == "approved"

    after = crm.get_account("001MARI")
    new_id = after["chow_current_account"]
    assert writer.differences(before, after) == ["chow_current_account"]
    assert after["parent_id"] == CEDAR and after["status"] == "Active"
    new = crm.get_account(new_id)
    assert (new["parent_id"], new["name"], new["billing_street"]) == (
        BELL, "Bellhaven of Marietta", "805 Colegate Dr")


def test_after_a_change_of_ownership_the_old_account_is_not_proposed_as_a_duplicate(env):
    run(env)
    chow = next(p for p in pending(env, "chow") if p["payload"]["subject"] == "001MARI")
    decide(env, chow)
    again = run(env)
    assert again["new_in_queue"] == 0
    assert [p for p in env[2].list() if "001MARI" in p["key"] and p["kind"] != "chow"] == []
    # And the new Bellhaven account for the building is simply "no change".
    assert all(p["payload"]["title"] != "Bellhaven of Marietta" for p in pending(env))


def test_change_of_ownership_retry_does_not_create_a_second_account(env):
    _, crm, _ = env
    run(env)
    chow = next(p for p in pending(env, "chow") if p["payload"]["subject"] == "001MARI")
    crm.fail_updates = 1                      # the API fails on the second write
    first = decide(env, chow)
    assert first["status"] == "failed"
    assert crm.get_account("001MARI")["chow_current_account"] == ""

    retry = decide(env, env[2].get(chow["id"]))
    assert retry["status"] == "approved"
    creates = [w for w in crm.writes if w[0] == "create"]
    assert len(creates) == 1                  # still only one new account
    assert crm.get_account("001MARI")["chow_current_account"] == creates[0][1]


def test_change_of_ownership_out_of_bellhaven_links_to_the_existing_account(env):
    _, crm, _ = env
    run(env)
    chow = next(p for p in pending(env, "chow") if p["payload"]["subject"] == "001SAND")
    assert decide(env, chow)["status"] == "approved"
    assert [w[0] for w in crm.writes] == ["update"]           # nothing was created
    sand = crm.get_account("001SAND")
    assert (sand["chow_current_account"], sand["parent_id"]) == ("001MILL1", BELL)


def test_duplicate_gets_the_survivor_id_and_the_duplicate_status(env):
    _, crm, _ = env
    run(env)
    assert decide(env, pending(env, "duplicate")[0])["status"] == "approved"
    loser = crm.get_account("001OWO2")
    assert (loser["duplicate_of_account"], loser["status"]) == ("001OWO1", settings.DUPLICATE_STATUS)


def test_new_account_is_not_created_twice(env):
    _, crm, _ = env
    run(env)
    new = pending(env, "new")[0]
    decide(env, new)
    decide(env, new)                          # a double click
    assert len([w for w in crm.writes if w[0] == "create"]) == 1


def test_account_edited_after_the_proposal_is_not_written(env):
    _, crm, _ = env
    run(env)
    fix = pending(env, "fix")[0]
    crm.update_account("001CHAG", {"phone": "(000) 000-0000"})   # someone else edits it
    crm.writes.clear()
    result = decide(env, fix)
    assert result["status"] == "stale" and "phone" in result["message"]
    assert crm.writes == []
    # The next run looks again; same facts, fresh snapshot, reviewable again.
    run(env)
    assert decide(env, pending(env, "fix")[0])["status"] == "approved"


def test_a_field_the_server_ignores_is_reported(env):
    _, crm, _ = env
    crm.ignored_fields = {"note"}
    run(env)
    result = decide(env, pending(env, "dropped")[0])
    assert result["status"] == "failed" and "note" in result["message"]
    assert [c["landed"] for c in result["checks"]] == [True, False]


def test_a_broken_scrape_proposes_nothing_and_leaves_the_queue_alone(env):
    locations, crm, store = env
    run(env)
    before = store.counts()
    # The site still claims 5 communities but only 2 pages load.
    summary = run_once(SITE, crm, store, fake_site(locations[:2], claimed=5))
    assert summary["ok"] is False and "home page says 5" in summary["error"]
    assert store.counts() == before and crm.writes == []
