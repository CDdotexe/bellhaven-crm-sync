"""One test (or more) for each bug the two independent reviews found.

The numbers match the fix list. Every test runs on the fake CRM.
"""
import pytest
from bs4 import BeautifulSoup

import app as review_app
import scraper
import settings
import writer
from fake_crm import FakeCrm
from run import run_once
from store import Store
from tests.helpers import BELL, CEDAR, HARBOR, MILL, SITE, acct, fake_site, loc, parents
from tests.test_pipeline import world


def kettering():
    """Three copies of one building, none under Bellhaven, plus the Sandusky pair."""
    locations = [loc("Bellhaven of Kettering", street="3313 Wilmington Pike", zip_="45429"),
                 loc("Bellhaven of Owosso", street="1120 W Main St", zip_="48867",
                     phone="(734) 503-1363"),
                 loc("Bellhaven of Marietta", street="805 Colegate Dr", zip_="45750"),
                 loc("Amberly Manor", street="4390 Darrow Rd", city="Hudson", zip_="44236")]
    accounts = parents() + [
        acct("001KH", "Kettering Care Centre", parent_id=HARBOR, street="3313 Wilmington Pike", zip_="45429"),
        acct("001KC", "Kettering Senior Campus", parent_id=CEDAR, street="3313 Wilmington Pk", zip_="45429"),
        acct("001KN", "Kettering Nursing & Rehabilitation", parent_id="", street="3313 Wilmington Pike", zip_="45429"),
        acct("001OWO1", "Bellhaven of Owosso", street="1120 W Main St", zip_="48867", phone="(734) 503-1363"),
        acct("001OWO2", "Bellhaven of Owosso", street="1120 West Main Street", zip_="48867"),
        acct("001MARI", "Bellhaven of Marietta", parent_id=CEDAR, street="805 Colegate Drive",
             zip_="45750", revenue=51250, ar=3800),
        acct("001SAND", "Bellhaven of Sandusky", street="2715 Columbus Ave", zip_="44870",
             revenue=130000, ar=5200),
        acct("001MILL1", "Millstone Care of Sandusky", parent_id=MILL, street="2715 Columbus Ave", zip_="44870"),
    ]
    return locations, FakeCrm(accounts)


class Review:
    """A reviewer at the app: run the pipeline, find a proposal, click a button."""
    def __init__(self, tmp_path, make=kettering):
        self.locations, self.crm = make()
        self.store = Store(str(tmp_path / "decisions.db"))
        self.run()

    def run(self, locations=None):
        return run_once(SITE, self.crm, self.store, fake_site(locations or self.locations))

    def find(self, kind, subject):
        rows = [r for r in self.store.list(kind=kind)
                if r["payload"]["subject"] == subject and r["status"] != "superseded"]
        assert len(rows) == 1, [(r["key"], r["status"]) for r in self.store.list()]
        return rows[0]

    def approve(self, kind, subject):
        row = self.find(kind, subject)
        writer.approve(self.store, self.crm, row["id"])
        return self.store.get(row["id"])

    def reject(self, kind, subject):
        self.store.decide(self.find(kind, subject)["id"], "rejected")


@pytest.fixture
def rv(tmp_path):
    return Review(tmp_path)


# --- 1. Check the target before linking ---------------------------------
def test_1_duplicate_is_refused_while_its_survivor_is_not_under_bellhaven(rv):
    rv.reject("fix", "001KH")                       # the survivor stays under Harborview
    for loser in ("001KC", "001KN"):
        row = rv.approve("duplicate", loser)
        assert row["status"] == "pending"           # still open, not lost
        assert "Not written" in row["result"]["message"]
        assert "first" in row["result"]["message"]  # says what to approve first
        assert "is not under Bellhaven Senior Living" in row["result"]["message"]
    assert rv.crm.writes == []
    assert rv.crm.get_account("001KC")["status"] == "Active"


def test_1_duplicates_go_through_once_the_survivor_is_approved(rv):
    assert rv.approve("fix", "001KH")["status"] == "approved"
    for loser in ("001KC", "001KN"):
        assert rv.approve("duplicate", loser)["status"] == "approved"
        got = rv.crm.get_account(loser)
        assert (got["duplicate_of_account"], got["status"]) == ("001KH", settings.DUPLICATE_STATUS)
    assert rv.run()["proposals_found"] == 4         # Owosso, Marietta, Sandusky and Amberly are still undecided


@pytest.mark.parametrize("edit, word", [
    ({"status": "Inactive"}, "Inactive"),
    ({"duplicate_of_account": "001X"}, "duplicate"),
    ({"chow_current_account": "001X"}, "linked"),
    ({"billing_street": "9 Other Rd"}, "address"),
    ({"parent_id": CEDAR}, "not under"),
])
def test_1_duplicate_is_refused_when_the_survivor_is_no_longer_fit(rv, edit, word):
    rv.crm.accounts["001OWO1"].update(edit)         # someone changes the survivor after the run
    row = rv.approve("duplicate", "001OWO2")
    assert row["status"] == "pending" and word in row["result"]["message"]
    assert rv.crm.writes == []


def test_1_change_of_ownership_is_refused_when_the_existing_target_changed_parent(rv):
    rv.crm.accounts["001MILL1"]["parent_id"] = CEDAR
    row = rv.approve("chow", "001SAND")
    assert row["status"] == "pending" and rv.crm.writes == []
    assert rv.crm.get_account("001SAND")["chow_current_account"] == ""


def test_1_old_account_is_not_linked_if_the_new_account_did_not_save_correctly(rv):
    rv.crm.ignored_fields = {"parent_id"}           # the new account lands with no parent
    row = rv.approve("chow", "001MARI")
    assert row["status"] == "failed"
    assert rv.crm.get_account("001MARI")["chow_current_account"] == ""


def test_1_survivor_is_listed_above_its_duplicates(rv):
    order = [(r["kind"], r["payload"]["subject"]) for r in rv.store.list()]
    assert order.index(("fix", "001KH")) < order.index(("duplicate", "001KC"))
    assert order.index(("fix", "001KH")) < order.index(("duplicate", "001KN"))
    html = review_app.create_app(rv.crm, rv.store, "REHEARSAL").test_client().get("/").get_data(as_text=True)
    assert html.index("<h2>Bellhaven of Kettering</h2>") < html.index("<h2>Kettering Senior Campus</h2>")


# --- 2. Rejected duplicates must stay rejected ---------------------------
def test_2_rejected_duplicates_do_not_come_back_after_the_survivor_is_renamed(rv):
    rv.reject("duplicate", "001KC")
    rv.reject("duplicate", "001KN")
    assert rv.approve("fix", "001KH")["status"] == "approved"   # renames the survivor
    assert rv.run()["new_in_queue"] == 0
    assert rv.find("duplicate", "001KC")["status"] == "rejected"


# --- 3. Undecided proposals must not vanish -------------------------------
def test_3_a_proposal_returns_when_a_fact_changes_and_changes_back(rv):
    row = rv.find("fix", "001KH")
    rv.crm.accounts["001KH"]["outstanding_ar"] = 500
    rv.crm.accounts["001KH"]["lifetime_revenue"] = 900    # now it needs a change of ownership
    rv.run()
    assert rv.store.get(row["id"])["status"] == "superseded"
    rv.crm.accounts["001KH"]["outstanding_ar"] = 0
    rv.crm.accounts["001KH"]["lifetime_revenue"] = 0
    rv.run()
    assert rv.store.get(row["id"])["status"] == "pending"


# --- 4. Partly saved writes ----------------------------------------------
def test_4_retry_finishes_the_account_it_created_and_never_creates_another(rv):
    rv.crm.ignored_fields = {"billing_zip"}         # the create saves everything but the zip
    assert rv.approve("new", "amberly-manor")["status"] == "failed"
    rv.crm.ignored_fields = set()
    assert rv.approve("new", "amberly-manor")["status"] == "approved"
    made = [a for a in rv.crm.accounts.values() if a["name"] == "Amberly Manor"]
    assert len(made) == 1 and made[0]["billing_zip"] == "44236"


def test_4_no_second_create_when_the_reply_to_the_first_had_no_id(rv):
    rv.crm.reply_without_id = True
    rv.crm.ignored_fields = {"billing_zip"}         # so it cannot be found by address either
    assert rv.approve("new", "amberly-manor")["status"] == "failed"
    rv.approve("new", "amberly-manor")
    rv.approve("new", "amberly-manor")
    assert len([w for w in rv.crm.writes if w[0] == "create"]) == 1


def test_4_a_write_that_landed_but_lost_its_reply_is_approved_on_retry(rv):
    rv.crm.lose_replies = 1
    assert rv.approve("fix", "001KH")["status"] == "failed"
    row = rv.approve("fix", "001KH")                # retry: our own change is not "the account changed"
    assert row["status"] == "approved", row["result"]["message"]
    assert len(rv.crm.writes) == 1                  # nothing was written twice


def test_4_retry_after_a_partly_saved_duplicate_finishes_it(rv):
    rv.crm.ignored_fields = {"status"}
    assert rv.approve("duplicate", "001OWO2")["status"] == "failed"
    rv.crm.ignored_fields = set()
    assert rv.approve("duplicate", "001OWO2")["status"] == "approved"
    assert rv.crm.get_account("001OWO2")["status"] == settings.DUPLICATE_STATUS


def test_4_a_failed_proposal_stays_visible_after_a_later_run(rv):
    rv.crm.ignored_fields = {"status"}
    row = rv.approve("duplicate", "001OWO2")
    assert row["status"] == "failed"
    rv.run()                                        # the matcher now sees the half-done account as settled
    assert rv.store.get(row["id"])["status"] == "failed"


def test_4_change_of_ownership_retry_after_a_lost_reply_on_the_link(rv):
    rv.crm.lose_replies = 1                         # the link is saved but the reply is lost
    assert rv.approve("chow", "001MARI")["status"] == "failed"
    assert rv.approve("chow", "001MARI")["status"] == "approved"
    assert len([w for w in rv.crm.writes if w[0] == "create"]) == 1


# --- 5. Rehearsal and live must not share a port --------------------------
def test_5_rehearsal_runs_on_its_own_port():
    assert review_app.port_for("REHEARSAL") == 8791
    assert review_app.port_for("LIVE") != review_app.port_for("REHEARSAL")


# --- 6. Undo a rejection ---------------------------------------------------
def test_6_reopen_puts_a_rejected_proposal_back_to_pending(rv):
    client = review_app.create_app(rv.crm, rv.store, "REHEARSAL").test_client()
    row = rv.find("fix", "001KH")
    client.post(f"/reject/{row['id']}")
    assert "Reopen" in client.get("/?view=done").get_data(as_text=True)
    client.post(f"/reopen/{row['id']}")
    assert rv.store.get(row["id"])["status"] == "pending"
    client.post(f"/approve/{row['id']}")
    assert rv.store.get(row["id"])["status"] == "approved"


def test_6_reopen_does_nothing_to_an_approved_proposal(rv):
    client = review_app.create_app(rv.crm, rv.store, "REHEARSAL").test_client()
    row = rv.approve("fix", "001KH")
    client.post(f"/reopen/{row['id']}")
    assert rv.store.get(row["id"])["status"] == "approved"


# --- 7. Blank website fields stop the run ----------------------------------
PAGE = ('<h1>{name}</h1><dl><dt>Address</dt><dd>{street}<br>Akron, OH 44313</dd>'
        '<dt>Care Offerings</dt><dd><span>{care}</span></dd>'
        '<dt>Administrator</dt><dd>{administrator}</dd><dt>Phone</dt><dd>{phone}</dd></dl>')
GOOD = {"name": "A One", "street": "1 Main St", "care": "Assisted Living",
        "administrator": "Pat Doe", "phone": "(330) 555-0100"}


def test_7_a_complete_page_is_accepted():
    assert scraper.parse_detail(BeautifulSoup(PAGE.format(**GOOD), "html.parser"), "a-one")["name"] == "A One"


@pytest.mark.parametrize("field", ["name", "street", "care", "administrator", "phone"])
def test_7_a_blank_field_on_a_community_page_is_an_error(field):
    html = PAGE.format(**{**GOOD, field: " "})
    with pytest.raises(scraper.ScrapeError):
        scraper.parse_detail(BeautifulSoup(html, "html.parser"), "a-one")


def test_7_a_blank_name_stops_the_run_and_proposes_nothing(tmp_path):
    locations, crm = world()
    store = Store(str(tmp_path / "decisions.db"))
    locations[0]["name"] = ""
    summary = run_once(SITE, crm, store, fake_site(locations))
    assert summary["ok"] is False and store.counts() == {}


@pytest.mark.parametrize("field, blank", [("name", ""), ("street", " "), ("administrator", ""),
                                          ("phone", ""), ("care", []), ("care", [""])])
def test_7_the_matcher_also_refuses_a_location_with_a_blank_field(field, blank):
    import matcher
    site = loc("Bellhaven of Akron")
    site[field] = blank
    with pytest.raises(matcher.MatchError, match="blank field"):
        matcher.match([site], parents() + [acct("001A", "Bellhaven of Akron")], [])
