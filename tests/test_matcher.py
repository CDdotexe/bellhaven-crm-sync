"""Matcher tests. Rows are modelled on the real messy cases in the sandbox."""
import pytest

import settings
from matcher import MatchError, match
from tests.helpers import BELL, CEDAR, HARBOR, MILL, acct, contact, loc, parents


def run(locations, accounts, contacts=()):
    outcomes, proposals = match(locations, parents() + accounts, list(contacts))
    return outcomes, proposals


def only(proposals):
    assert len(proposals) == 1, [p["key"] for p in proposals]
    return proposals[0]


# --- matching -----------------------------------------------------------
def test_abbreviations_are_not_a_difference():
    o, p = run([loc("Bellhaven of Toledo", street="4850 NW Sylvania Ave", zip_="43623")],
               [acct("001A", "Bellhaven of Toledo", street="4850 Northwest Sylvania Avenue",
                     zip_="43623")])
    assert p == [] and o[0]["outcome"] == "no_change"


def test_portsmouth_wrong_zip_matches_its_account_and_fixes_the_zip():
    site = loc("Bellhaven of Portsmouth", street="2222 Gallia St", city="Portsmouth",
               zip_="45662", phone="(330) 431-2495")
    crm = acct("001P", "Bellhaven of Portsmouth", street="2222 Gallia St", city="Portsmouth",
               zip_="45626", phone="(330) 431-2495")
    p = only(run([site], [crm])[1])
    assert (p["kind"], p["subject"]) == ("fix", "001P")
    assert p["action"]["body"] == {"billing_zip": "45662"}


def test_ashtabula_po_box_matches_its_account_and_fixes_the_street():
    site = loc("Bellhaven of Ashtabula", street="3156 W Prospect Rd", city="Ashtabula",
               zip_="44004", administrator="Ned Green", phone="(260) 440-0000")
    crm = acct("001B", "Bellhaven of Ashtabula", street="PO Box 517", city="Ashtabula",
               zip_="44004", phone="(260) 999-9999")
    # Phone differs here, so the administrator contact is what confirms it.
    p = only(run([site], [crm], [contact("001B", "Ned Green")])[1])
    assert (p["kind"], p["subject"]) == ("fix", "001B")
    assert p["action"]["body"] == {"billing_street": "3156 W Prospect Rd"}


def test_same_city_and_name_without_phone_or_administrator_is_not_a_match():
    site = loc("Bellhaven of Ashtabula", street="3156 W Prospect Rd", city="Ashtabula", zip_="44004")
    crm = acct("001B", "Bellhaven of Ashtabula", street="PO Box 517", city="Ashtabula", zip_="44004")
    kinds = sorted(p["kind"] for p in run([site], [crm])[1])
    assert kinds == ["dropped", "new"]   # shown to the reviewer as two separate questions


def test_same_name_in_another_city_is_not_a_match():
    site = loc("Amberly Manor", street="4390 Darrow Rd", city="Hudson", zip_="44236")
    crm = acct("001C", "Amberly Manor", parent_id=CEDAR, street="918 S Nevada Ave",
               city="Colorado Springs", state="CO", zip_="80903")
    p = only(run([site], [crm])[1])
    assert p["kind"] == "new"
    assert any("turned down" in line and "001C" in line for line in p["evidence"])


def test_same_zip_different_street_is_not_a_match():
    site = loc("Bellhaven at Union Square", street="118 Union Square Dr", city="New Albany", zip_="43054")
    crm = acct("001U", "Union Square Senior Living", parent_id=CEDAR, street="240 Market St",
               city="New Albany", zip_="43054")
    assert only(run([site], [crm])[1])["kind"] == "new"


def test_same_street_number_and_zip_but_different_street_name_is_not_a_match():
    site = loc("Bellhaven of Akron", street="55 Ridgewood Ave")
    crm = acct("001R", "Bellhaven of Akron", street="55 Market St")
    assert sorted(p["kind"] for p in run([site], [crm])[1]) == ["dropped", "new"]


# --- fixes and the ownership rule ---------------------------------------
def test_outdated_name_is_a_fix():
    p = only(run([loc("Bellhaven of Chagrin Falls")], [acct("001A", "Riverbend Manor Care Center")])[1])
    assert p["action"] == {"type": "update", "account_id": "001A",
                           "body": {"name": "Bellhaven of Chagrin Falls"}}


def test_wrong_parent_without_open_ar_is_reparented_directly():
    p = only(run([loc("Bellhaven Crossings of Lima")],
                 [acct("001L", "Bellhaven Crossings of Lima", parent_id=HARBOR, revenue=47000, ar=0)])[1])
    assert p["kind"] == "fix" and p["action"]["body"] == {"parent_id": BELL}


def test_no_parent_at_all_is_reparented_directly():
    p = only(run([loc("Bellhaven Meadows of Findlay")],
                 [acct("001F", "Bellhaven Meadows of Findlay", parent_id="", revenue=22000)])[1])
    assert p["action"]["body"] == {"parent_id": BELL}


def test_wrong_parent_with_revenue_and_ar_is_a_change_of_ownership():
    old = acct("001M", "Bellhaven of Marietta", parent_id=CEDAR, street="805 Colegate Drive",
               revenue=51250, ar=3800)
    p = only(run([loc("Bellhaven of Marietta", street="805 Colegate Dr")], [old])[1])
    assert p["kind"] == "chow"
    a = p["action"]
    assert (a["old_id"], a["correct_parent_id"], a["link_to"]) == ("001M", BELL, None)
    assert a["create_body"]["parent_id"] == BELL
    assert a["create_body"]["name"] == "Bellhaven of Marietta"
    assert "body" not in a            # nothing on the old account is edited


def test_care_type_uses_the_mapping_and_accepts_either_offering():
    site = loc("Bellhaven Shores of Erie", care=("Assisted Living", "Memory Support"))
    assert run([site], [acct("001E", "Bellhaven Shores of Erie", care_type="Memory Care")])[1] == []
    p = only(run([site], [acct("001E", "Bellhaven Shores of Erie", care_type="Skilled Nursing")])[1])
    assert p["action"]["body"] == {"care_type": "Assisted Living"}


def test_phone_difference_is_evidence_only():
    o, p = run([loc("Bellhaven of Akron", phone="(330) 111-1111")],
               [acct("001A", "Bellhaven of Akron", phone="(330) 222-2222")])
    assert p == []


# --- several accounts at one address ------------------------------------
def test_duplicate_under_bellhaven_keeps_the_copy_that_matches_the_website():
    site = loc("Bellhaven of Owosso", administrator="Gloria Lambert", phone="(734) 503-1363")
    a = acct("001A", "Bellhaven of Owosso", street="1 Main Street", phone="(330) 383-5991")
    b = acct("001B", "Bellhaven of Owosso", phone="(734) 503-1363")
    p = only(run([site], [a, b])[1])
    assert p["kind"] == "duplicate" and not p["judgment_call"]
    assert p["action"]["account_id"] == "001A"
    assert p["action"]["body"] == {"duplicate_of_account": "001B",
                                   "status": settings.DUPLICATE_STATUS}
    # The writer will re-check the survivor against this before linking.
    assert p["action"]["target"] == {"account_id": "001B", "name": "Bellhaven of Owosso",
                                     "parent_id": BELL,
                                     "parent_name": settings.BELLHAVEN_PARENT_NAME,
                                     "street": "1 Main St", "zip": "44313"}


def test_old_owner_copy_is_a_duplicate_of_the_bellhaven_account():
    bell = acct("001A", "Bellhaven Shores of Erie")
    old = acct("001H", "Harborview Shores of Erie", parent_id=HARBOR, street="1 Main Street")
    p = only(run([loc("Bellhaven Shores of Erie")], [bell, old])[1])
    assert p["kind"] == "duplicate" and p["action"]["body"]["duplicate_of_account"] == "001A"


def test_old_owner_copy_with_revenue_and_ar_is_linked_not_inactivated():
    bell = acct("001A", "Bellhaven Shores of Erie")
    old = acct("001H", "Harborview Shores of Erie", parent_id=HARBOR, revenue=9000, ar=500)
    p = only(run([loc("Bellhaven Shores of Erie")], [bell, old])[1])
    assert p["kind"] == "chow"
    assert (p["action"]["link_to"], p["action"]["create_body"]) == ("001A", None)


def test_three_copies_with_no_clear_winner_is_flagged_as_a_judgment_call():
    copies = [acct("001C", "Kettering Senior Campus", parent_id=CEDAR),
              acct("001H", "Kettering Care Centre", parent_id=HARBOR),
              acct("001N", "Kettering Nursing & Rehabilitation", parent_id="")]
    o, props = run([loc("Bellhaven of Kettering")], copies)
    fix = next(p for p in props if p["kind"] == "fix")
    assert fix["subject"] == "001H" and fix["judgment_call"]
    assert fix["action"]["body"] == {"name": "Bellhaven of Kettering", "parent_id": BELL}
    dups = [p for p in props if p["kind"] == "duplicate"]
    assert sorted(p["subject"] for p in dups) == ["001C", "001N"]
    assert all(p["judgment_call"] and p["action"]["body"]["duplicate_of_account"] == "001H"
               for p in dups)


# --- Bellhaven accounts that left the website ---------------------------
def test_gone_with_no_sign_of_a_new_owner_is_flagged_and_no_parent_is_guessed():
    p = only(run([], [acct("001A", "Bellhaven Care Center of Alliance")])[1])
    assert p["kind"] == "dropped"
    assert set(p["action"]["body"]) == {"status", "note"}
    assert p["action"]["body"] == {"status": settings.DROPPED_STATUS,
                                   "note": settings.DROPPED_NOTE}


def test_gone_with_new_owner_and_billing_history_links_to_the_existing_account():
    old = acct("001S", "Bellhaven of Sandusky", street="2715 Columbus Ave", revenue=130000, ar=5200)
    new = acct("001X", "Millstone Care of Sandusky", parent_id=MILL, street="2715 Columbus Ave")
    p = only(run([], [old, new])[1])
    assert p["kind"] == "chow" and p["subject"] == "001S"
    assert (p["action"]["link_to"], p["action"]["create_body"]) == ("001X", None)


def test_gone_with_new_owner_and_no_billing_history_is_a_duplicate_of_the_new_owners_account():
    old = acct("001S", "Bellhaven of Sandusky")
    new = acct("001X", "Millstone Care of Sandusky", parent_id=MILL)
    p = only(run([], [old, new])[1])
    assert p["kind"] == "duplicate" and p["action"]["body"]["duplicate_of_account"] == "001X"


# --- nothing is proposed twice ------------------------------------------
def test_accounts_already_settled_are_never_proposed_again():
    accounts = [
        acct("001NEW", "Bellhaven of Marietta"),                          # created by an approved CHOW
        acct("001OLD", "Bellhaven of Marietta", parent_id=CEDAR, revenue=51250, ar=3800,
             chow="001NEW"),                                              # old account, already linked
        acct("001DUP", "Bellhaven of Marietta", dup="001NEW", status="Inactive"),
        acct("001GONE", "Bellhaven of Alliance", street="9 Elm St", status=settings.DROPPED_STATUS),
    ]
    o, props = run([loc("Bellhaven of Marietta")], accounts)
    assert props == []
    assert {x["account_id"]: x["outcome"] for x in o} == {
        "001NEW": "no_change", "001DUP": "resolved", "001GONE": "resolved"}


def test_every_location_and_every_bellhaven_account_gets_exactly_one_outcome():
    accounts = [acct("001A", "Bellhaven of Akron"),
                acct("001B", "Bellhaven of Akron", street="1 Main Street"),
                acct("001C", "Bellhaven of Alliance", street="7 Oak St"),
                acct("001D", "Somebody Else", parent_id=CEDAR, street="5 Pine St")]
    o, _ = run([loc("Bellhaven of Akron"), loc("Bellhaven of Batavia", street="2000 Hospital Dr")],
               accounts)
    assert sorted(x["slug"] for x in o if x["slug"]) == ["bellhaven-of-akron", "bellhaven-of-batavia"]
    ids = [x["account_id"] for x in o if x["account_id"]]
    assert sorted(ids) == ["001A", "001B", "001C"]      # each once; the unrelated account is left out
