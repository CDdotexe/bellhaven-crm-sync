"""The review app, driven through Flask's test client against the fake CRM."""
import pytest

from app import create_app
from run import run_once
from store import Store
from tests.helpers import SITE, fake_site
from tests.test_pipeline import world


@pytest.fixture
def ctx(tmp_path):
    locations, crm = world()
    store = Store(str(tmp_path / "decisions.db"))
    run_once(SITE, crm, store, fake_site(locations))
    return create_app(crm, store, mode="REHEARSAL").test_client(), crm, store


def test_queue_shows_every_proposal_with_evidence_and_money(ctx):
    client, _, _ = ctx
    html = client.get("/").get_data(as_text=True)
    assert html.count('class="card"') == 6
    assert "Riverbend Manor Care Center" in html and "Bellhaven of Chagrin Falls" in html
    assert "Revenue <b>$51,250</b>" in html and "Open AR <b>$3,800</b>" in html
    assert "SOP: revenue $51,250, open AR $3,800" in html


def test_filter_by_type(ctx):
    client, _, _ = ctx
    html = client.get("/?kind=chow").get_data(as_text=True)
    assert html.count('class="card"') == 2 and "Riverbend" not in html


def test_looking_at_the_queue_writes_nothing(ctx):
    client, crm, _ = ctx
    client.get("/"); client.get("/?view=all")
    assert crm.writes == []


def test_approve_writes_and_shows_that_it_landed(ctx):
    client, crm, store = ctx
    fix = store.list(kind="fix")[0]
    html = client.post(f"/approve/{fix['id']}", follow_redirects=True).get_data(as_text=True)
    assert crm.get_account("001CHAG")["name"] == "Bellhaven of Chagrin Falls"
    assert "Written and confirmed in the CRM." in html
    assert store.get(fix["id"])["status"] == "approved"


def test_reject_writes_nothing_and_cannot_be_approved_afterwards(ctx):
    client, crm, store = ctx
    fix = store.list(kind="fix")[0]
    client.post(f"/reject/{fix['id']}")
    client.post(f"/approve/{fix['id']}")
    assert crm.writes == [] and store.get(fix["id"])["status"] == "rejected"


def test_approving_twice_writes_once(ctx):
    client, crm, store = ctx
    fix = store.list(kind="fix")[0]
    client.post(f"/approve/{fix['id']}"); client.post(f"/approve/{fix['id']}")
    assert len(crm.writes) == 1
