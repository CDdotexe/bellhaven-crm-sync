"""Every rule someone might ask to change lives here. Nothing else holds a threshold."""

# --- Who we are syncing -------------------------------------------------
BELLHAVEN_PARENT_NAME = "Bellhaven Senior Living (Parent Account)"
PARENT_SUFFIX = "(Parent Account)"  # how the CRM marks a parent-company account

# --- Scraper ------------------------------------------------------------
# The home page says "we proudly serve 35 communities". The number is read
# fresh on every run and the scrape must find exactly that many, or the run
# stops and proposes nothing.
COUNT_PATTERN = r"(\d+)\s+communities"
MAX_DIRECTORY_PAGES = 50  # safety stop in case "Next" links ever loop

# --- Match strictness ---------------------------------------------------
# Address match: same street number, same zip, and street names at least
# this similar after abbreviations are evened out (1.0 = identical).
STREET_NAME_MIN = 1.0
# Fallback match (for a wrong zip or a PO Box): same city and state, names
# at least this similar, AND the phone or the administrator also matches.
FALLBACK_NAME_MIN = 0.90

# Street words that mean the same thing. Left side is rewritten to the right.
STREET_WORDS = {
    "street": "st", "avenue": "ave", "road": "rd", "drive": "dr",
    "lane": "ln", "boulevard": "blvd", "pike": "pk", "court": "ct",
    "north": "n", "south": "s", "east": "e", "west": "w",
    "northwest": "nw", "northeast": "ne", "southwest": "sw", "southeast": "se",
}

# --- Care type mapping (website wording -> CRM care_type) ---------------
CARE_TYPE_MAP = {
    "Assisted Living": "Assisted Living",
    "Memory Support": "Memory Care",
    "Short-Term Rehabilitation & Nursing": "Skilled Nursing",
}

# --- Ownership rule (the SOP) -------------------------------------------
# An account with revenue ABOVE this AND open AR ABOVE this is never
# re-parented. It is left exactly as it is and only chow_current_account
# is set, pointing at the account under the correct parent.
SOP_MIN_REVENUE = 0
SOP_MIN_AR = 0

# --- Several accounts at one address: which one survives? ---------------
# Checked in this order. If only the last rule separates the top two, the
# proposal is flagged as a judgment call for the reviewer.
#   1. already under the Bellhaven parent
#   2. its phone or a contact matches the website's phone / administrator
#   3. it has billing history (revenue)
#   4. its current parent is in PREFERRED_OLD_OWNERS
# The About page says the whole Harborview group joined Bellhaven, but only
# "select" Cedar Trail communities did, so a Harborview copy is the safer
# pick when nothing else separates them.
PREFERRED_OLD_OWNERS = ["Harborview Care Group (Parent Account)"]

# --- Accounts under Bellhaven that dropped off the website --------------
# Missing from the site does not prove a sale, so we never guess a parent.
DROPPED_STATUS = "Needs Review"
DROPPED_NOTE = (
    "No longer listed on the Bellhaven website and no account for a new "
    "owner was found at this address. Confirm whether it was sold or closed."
)

# --- Duplicates ---------------------------------------------------------
DUPLICATE_STATUS = "Inactive"

# --- Review app ---------------------------------------------------------
APP_HOST = "127.0.0.1"  # local only
APP_PORT = 8790
REHEARSAL_PORT = 8791   # its own port, so a leftover rehearsal tab can never reach the live app
DB_PATH = "data/decisions.db"
