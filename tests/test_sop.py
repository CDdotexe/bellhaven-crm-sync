"""The ownership rule, one test per combination of revenue and open AR."""
import pytest

import settings
import sop
from tests.helpers import acct


@pytest.mark.parametrize("revenue, ar, expected", [
    (50000, 3800, "chow"),      # revenue AND open AR: keep the old account, link it
    (50000, 0, "reparent"),     # revenue, no open AR
    (0, 3800, "reparent"),      # open AR, no revenue history
    (0, 0, "reparent"),         # neither
])
def test_every_combination(revenue, ar, expected):
    assert sop.parent_change(acct("001A", "A", revenue=revenue, ar=ar)) == expected


def test_thresholds_come_from_settings(monkeypatch):
    a = acct("001A", "A", revenue=50000, ar=500)
    assert sop.parent_change(a) == "chow"               # with the assignment's rule: any AR above 0
    monkeypatch.setattr(settings, "SOP_MIN_AR", 1000)   # the rule is read from settings each time
    assert sop.parent_change(a) == "reparent"
