"""The CRM client must hand back the whole list or fail, never part of it."""
import pytest

from crm import Crm, CrmError
from run import run_once
from store import Store
from tests.helpers import SITE, fake_site, loc


def crm_serving(pages, total):
    """A Crm whose GETs return these pages of rows, with no network."""
    crm = Crm("http://crm", "token")
    def call(method, path, params=None, **kw):
        assert method == "GET"
        page = params["page"]
        rows = pages[page - 1] if page <= len(pages) else []
        return {"data": rows, "page": page, "page_size": 100, "total": total}
    crm._call = call
    return crm


def rows(*ids):
    return [{"account_id": i} for i in ids]


def test_all_pages_are_joined():
    crm = crm_serving([rows("a", "b"), rows("c")], total=3)
    assert [a["account_id"] for a in crm.list_accounts()] == ["a", "b", "c"]


def test_empty_page_before_the_total_is_an_error():
    crm = crm_serving([rows("a", "b"), []], total=5)
    with pytest.raises(CrmError, match="reports 5 rows but 2 came back"):
        crm.list_accounts()


def test_the_same_row_on_two_pages_is_an_error():
    crm = crm_serving([rows("a", "b"), rows("b")], total=3)
    with pytest.raises(CrmError, match="2 unique ids"):
        crm.list_accounts()


def test_an_incomplete_crm_list_stops_the_run_and_proposes_nothing(tmp_path):
    crm = crm_serving([rows("a", "b"), []], total=5)
    store = Store(str(tmp_path / "decisions.db"))
    summary = run_once(SITE, crm, store, fake_site([loc("Bellhaven of Akron")]))
    assert summary["ok"] is False and "incomplete" in summary["error"]
    assert store.counts() == {}
