"""Read every Bellhaven community from the website.

Fails closed: if any page fails, a field is missing, or the number of
communities found is not the number the home page claims, ScrapeError is
raised and the caller proposes nothing. A broken scrape must never look
like "Bellhaven sold 20 buildings".
"""
import re

import requests
from bs4 import BeautifulSoup

import settings


class ScrapeError(Exception):
    pass


def http_fetch(url):
    """Return (status_code, html). Network errors become ScrapeError."""
    try:
        r = requests.get(url, timeout=20)
    except requests.RequestException as e:
        raise ScrapeError(f"could not reach {url}: {e}")
    return r.status_code, r.text


def _get(fetch, url):
    status, html = fetch(url)
    if status != 200:
        raise ScrapeError(f"{url} returned HTTP {status}")
    return BeautifulSoup(html, "html.parser")


def _community_links(soup):
    """Slugs of every /communities/<slug> link on a page."""
    slugs = []
    for a in soup.find_all("a", href=True):
        m = re.fullmatch(r"/communities/([a-z0-9-]+)", a["href"])
        if m:
            slugs.append(m.group(1))
    return slugs


def claimed_count(home_soup):
    """The number of communities the home page says Bellhaven runs."""
    m = re.search(settings.COUNT_PATTERN, home_soup.get_text(" "))
    if not m:
        raise ScrapeError("home page no longer states how many communities there are")
    return int(m.group(1))


def parse_detail(soup, slug):
    """One community page -> dict. Raises ScrapeError if anything is missing."""
    def field(label):
        dt = soup.find("dt", string=label)
        if dt is None or dt.find_next_sibling("dd") is None:
            raise ScrapeError(f"{slug}: no '{label}' on the page")
        return dt.find_next_sibling("dd")

    def text(node, what):
        value = node.get_text(" ", strip=True) if node else ""
        if not value:
            # An empty tag would otherwise become a proposal to blank a CRM field.
            raise ScrapeError(f"{slug}: the {what} is blank on the page")
        return value

    name = text(soup.find("h1"), "name")

    # Address is "street<br>City, ST 12345"
    lines = list(field("Address").stripped_strings)
    m = re.fullmatch(r"(.+),\s*([A-Z]{2})\s+(\d{5})", lines[-1]) if len(lines) == 2 else None
    if not m:
        raise ScrapeError(f"{slug}: could not read the address {lines}")

    badges = field("Care Offerings").find_all("span")
    if not badges:
        raise ScrapeError(f"{slug}: no care offerings listed")
    care = [text(b, "care offering") for b in badges]
    administrator = text(field("Administrator"), "administrator")
    phone = text(field("Phone"), "phone")

    return {
        "slug": slug,
        "name": name,
        "street": lines[0],
        "city": m.group(1),
        "state": m.group(2),
        "zip": m.group(3),
        "care": care,
        "administrator": administrator,
        "phone": phone,
    }


def scrape(site_url, fetch=http_fetch):
    """Return the list of communities, or raise ScrapeError."""
    site_url = site_url.rstrip("/")
    home = _get(fetch, site_url + "/")
    expected = claimed_count(home)

    # Some communities are only mentioned on the home page (a "new this
    # year" notice), so collect links from there as well as the directory.
    slugs = _community_links(home)

    url, seen_pages = site_url + "/communities", set()
    while url and url not in seen_pages and len(seen_pages) < settings.MAX_DIRECTORY_PAGES:
        seen_pages.add(url)
        page = _get(fetch, url)
        slugs += _community_links(page)
        # Follow "Next" until it disappears. Asking for a page past the end
        # just repeats the last one, so counting pages would not work.
        nxt = page.find("a", string=re.compile(r"Next"))
        url = site_url + nxt["href"] if nxt else None

    slugs = sorted(set(slugs))
    locations = [parse_detail(_get(fetch, f"{site_url}/communities/{s}"), s) for s in slugs]

    if len(locations) != expected:
        raise ScrapeError(
            f"found {len(locations)} communities but the home page says {expected}"
        )
    return locations
