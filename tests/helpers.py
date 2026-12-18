"""Small builders so each test only spells out the fields it cares about."""
BELL = "001BELL"
CEDAR = "001CEDAR"
HARBOR = "001HARBOR"
MILL = "001MILL"


def parent(account_id, name):
    return acct(account_id, f"{name} (Parent Account)", parent_id="", street="", city="",
                state="", zip_="", care_type="")


def parents():
    return [parent(BELL, "Bellhaven Senior Living"), parent(CEDAR, "Cedar Trail Communities"),
            parent(HARBOR, "Harborview Care Group"), parent(MILL, "Millstone Health Partners")]


def acct(account_id, name, parent_id=BELL, street="1 Main St", city="Akron", state="OH",
         zip_="44313", care_type="Assisted Living", status="Active", phone="(330) 555-0001",
         revenue=0, ar=0, chow="", dup="", note=""):
    return {"account_id": account_id, "name": name, "parent_id": parent_id,
            "billing_street": street, "billing_city": city, "billing_state": state,
            "billing_zip": zip_, "care_type": care_type, "status": status, "phone": phone,
            "lifetime_revenue": revenue, "outstanding_ar": ar,
            "chow_current_account": chow, "duplicate_of_account": dup, "note": note,
            "updated_at": "2026-12-18 08:58:01Z"}


def loc(name, street="1 Main St", city="Akron", state="OH", zip_="44313",
        care=("Assisted Living",), administrator="Pat Doe", phone="(330) 555-9999"):
    return {"slug": name.lower().replace(" ", "-"), "name": name, "street": street,
            "city": city, "state": state, "zip": zip_, "care": list(care),
            "administrator": administrator, "phone": phone}


def contact(account_id, name):
    return {"contact_id": "003" + name, "account_id": account_id, "name": name,
            "title": "Administrator", "is_active": True}


SITE = "http://site"


def fake_site(locations, claimed=None):
    """A fetch() for the scraper that serves these locations as web pages."""
    pages = {f"{SITE}/": f"<p>we proudly serve {claimed or len(locations)} communities</p>",
             f"{SITE}/communities": "".join(
                 f'<a href="/communities/{l["slug"]}">{l["name"]}</a>' for l in locations)}
    for l in locations:
        badges = "".join(f"<span>{c}</span>" for c in l["care"])
        pages[f'{SITE}/communities/{l["slug"]}'] = (
            f'<h1>{l["name"]}</h1><dl><dt>Address</dt><dd>{l["street"]}<br>'
            f'{l["city"]}, {l["state"]} {l["zip"]}</dd><dt>Care Offerings</dt><dd>{badges}</dd>'
            f'<dt>Administrator</dt><dd>{l["administrator"]}</dd>'
            f'<dt>Phone</dt><dd>{l["phone"]}</dd></dl>')
    return lambda url: (200, pages[url]) if url in pages else (404, "")
