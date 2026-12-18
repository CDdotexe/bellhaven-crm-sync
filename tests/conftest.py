"""Tests set their own rule values, so a live change in settings.py never turns them red.

The tests below check the logic with specific numbers (for example open AR
of $500 counts as "has AR"). Status words such as DROPPED_STATUS are read
from settings in each test instead.
"""
import pytest

import settings


@pytest.fixture(autouse=True)
def fixed_rules(monkeypatch):
    monkeypatch.setattr(settings, "SOP_MIN_REVENUE", 0)
    monkeypatch.setattr(settings, "SOP_MIN_AR", 0)
    monkeypatch.setattr(settings, "PREFERRED_OLD_OWNERS", ["Harborview Care Group (Parent Account)"])
