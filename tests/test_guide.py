"""The plain-English question and key facts on each card."""
import guide
from matcher import match
from tests.test_pipeline import world


def proposals():
    locations, crm = world()
    return match(locations, crm.list_accounts(), crm.list_contacts())[1]


def test_every_proposal_gets_a_question_both_outcomes_and_facts():
    for p in proposals():
        ask, yes, no = guide.question(p)
        assert ask.endswith("?") and yes.startswith("Yes.") and no
        assert guide.steps(p) and guide.suggest(p)[0] in ("Approve", "Reject")
        checks, otherwise = guide.verify(p)
        assert len(checks) >= 2 and otherwise
        shown = [line for _, lines in guide.evidence_groups(p) for line in lines]
        assert sorted(shown) == sorted(line for line in p["evidence"] if line)   # nothing hidden


def test_an_unpaid_bill_is_called_out_on_a_change_of_ownership():
    chow = [p for p in proposals() if p["kind"] == "chow" and p["ar"] == 3800]
    step = guide.steps(chow[0])[-1]
    assert step[2] == "warn" and "$3,800 unpaid" in step[1] and "stays as it is" in step[1]


def test_the_flag_question_says_the_owner_does_not_change():
    base = {"kind": "dropped", "changes": [], "snapshot": None, "location": None, "evidence": []}
    ask, yes, _ = guide.question(base)
    assert ask.startswith("Should someone check") and "owner does not change" in yes


def test_replacing_a_po_box_is_suggested_as_a_reject_and_a_judgment_call():
    p = {"kind": "fix", "judgment_call": False, "snapshot": {}, "location": {}, "evidence": [],
         "changes": [{"field": "billing_street", "current": "P.O. Box 517", "proposed": "1 Main St"}]}
    assert guide.suggest(p)[:2] == ("Reject", "Judgment call")


def test_phone_and_administrator_differences_are_weak_clues():
    p = {"evidence": ["Phone differs: CRM 1, website 2.", "Street and zip match the website: x.",
                      "Website administrator A is not a contact on this account."]}
    groups = dict(guide.evidence_groups(p))
    assert len(groups["Weak clue"]) == 2 and len(groups["Decides it"]) == 1
