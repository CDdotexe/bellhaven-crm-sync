"""Scraper tests use a fake website (a dict of pages), never the network."""
import pytest

from scraper import ScrapeError, scrape

SITE = "http://site"


def detail(name, street="1 Main St", city="Akron", state="OH", zip_="44313",
           care=("Assisted Living",)):
    badges = "".join(f'<span class="badge">{c}</span>' for c in care)
    return f"""<h1>{name}</h1><dl>
      <dt>Address</dt><dd>{street}<br>{city}, {state} {zip_}</dd>
      <dt>Care Offerings</dt><dd>{badges}</dd>
      <dt>Administrator</dt><dd>Pat Doe</dd>
      <dt>Phone</dt><dd>(330) 555-0100</dd></dl>"""


def make_site(claimed=3):
    """Three communities: two in the directory (one per page), one home-only."""
    return {
        f"{SITE}/": f'<p>Today we proudly serve {claimed} communities.</p>'
                    '<a href="/communities/c-new">New this year</a>',
        f"{SITE}/communities": '<a href="/communities/a-one">A</a>'
                               '<a href="/communities?page=2">Next &rarr;</a>',
        f"{SITE}/communities?page=2": '<a href="/communities/b-two">B</a>',
        f"{SITE}/communities/a-one": detail("A One"),
        f"{SITE}/communities/b-two": detail("B Two", care=("Assisted Living", "Memory Support")),
        f"{SITE}/communities/c-new": detail("C New", street="9 Elm Ave", city="New Carlisle"),
    }


def fetcher(pages):
    return lambda url: (200, pages[url]) if url in pages else (404, "")


def test_finds_every_community_including_home_page_only():
    locs = scrape(SITE, fetcher(make_site()))
    assert [l["slug"] for l in locs] == ["a-one", "b-two", "c-new"]
    c = locs[2]
    assert (c["name"], c["street"], c["city"], c["state"], c["zip"]) == (
        "C New", "9 Elm Ave", "New Carlisle", "OH", "44313")
    assert locs[1]["care"] == ["Assisted Living", "Memory Support"]


def test_count_is_read_from_home_page_each_run():
    # Same site, but the home page now claims 4: the run must stop.
    with pytest.raises(ScrapeError, match="found 3 communities but the home page says 4"):
        scrape(SITE, fetcher(make_site(claimed=4)))


def test_stops_when_a_page_fails():
    pages = make_site()
    del pages[f"{SITE}/communities/b-two"]
    with pytest.raises(ScrapeError, match="HTTP 404"):
        scrape(SITE, fetcher(pages))


def test_stops_when_home_page_has_no_count():
    pages = make_site()
    pages[f"{SITE}/"] = '<a href="/communities/c-new">New</a>'
    with pytest.raises(ScrapeError, match="no longer states"):
        scrape(SITE, fetcher(pages))


def test_stops_when_a_field_is_missing():
    pages = make_site()
    pages[f"{SITE}/communities/a-one"] = "<h1>A One</h1>"
    with pytest.raises(ScrapeError, match="no 'Address'"):
        scrape(SITE, fetcher(pages))


def test_a_last_page_that_links_to_itself_does_not_loop():
    pages = make_site()
    pages[f"{SITE}/communities?page=2"] += '<a href="/communities?page=2">Next</a>'
    assert len(scrape(SITE, fetcher(pages))) == 3
