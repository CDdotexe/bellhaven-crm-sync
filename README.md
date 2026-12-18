# Bellhaven CRM ownership sync

Clipboard Health analyst take-home. Every day this reads the Bellhaven Senior Living website, compares it with the CRM, and proposes corrections with evidence. A person approves or rejects each one in a small local app. Only approved proposals are written to the CRM.

Claude Code wrote the code. I directed it, checked its work, and made the decisions. `NOTES.md` is the running decision log.

## What it does

1. **Scrape** (`scraper.py`). Reads the home page, every directory page and every community page.
2. **Match** (`matcher.py`). Links each community to its CRM account and puts it in one outcome.
3. **Queue** (`store.py`). Saves proposals in a local SQLite file, with the decision made on each.
4. **Review** (`app.py`). Shows each proposal with current value, proposed value, evidence, revenue and open AR. Each card (`guide.py`) opens with the yes/no question it is asking, answers the review checklist step by step, sorts the evidence by how much it counts, suggests an answer with a confidence level, and lists what the reviewer should check before clicking. The suggestion comes from fixed rules and changes nothing. Approve writes; Reject does not.

The daily run (`run.py`) only reads. The Approve button is the only thing that writes.

## How to run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your token:

```
CRM_TOKEN=your token
CRM_BASE=https://analyst-assessment-production.up.railway.app/api/v1
SITE_URL=https://analyst-assessment-production.up.railway.app
```

| Command | What it does |
|---|---|
| `.venv/bin/python -m pytest -q` | Runs the 95 tests. None touch the network. |
| `.venv/bin/python run.py` | The daily run. Fills the queue. Never writes to the CRM. |
| `.venv/bin/python app.py` | Review app at http://127.0.0.1:8790. Approve writes to the real CRM. |
| `.venv/bin/python app.py --rehearse` | Same screens on a fake copy of the CRM, at http://127.0.0.1:8791. Safe to click anything. |
| `.venv/bin/python rehearse.py` | Approves everything on a fake copy, runs again, and checks every change landed and the second run is empty. |

The schedule is the cron line in `cron.txt`.

## Results on the sandbox

The website has 35 communities. The directory lists 34; the 35th is only linked from a notice on the home page. The CRM has 121 accounts, 29 of them under the Bellhaven parent.

| Outcome | Count | Examples |
|---|---|---|
| No change | 16 | Address differs only by "St" vs "Street" |
| Fix | 13 | 7 old names, 2 bad addresses, 4 wrong parents re-parented directly |
| Change of ownership | 3 | Marietta, Tiffin, Sandusky |
| New account | 4 | Batavia, Carlisle, Amberly Manor, Union Square |
| Duplicate | 7 | Second Owosso account; old-owner copies in Monroe, Erie, Port Clinton, Kettering |
| No longer listed | 2 | Alliance, Coldwater |

That is 29 proposals. A second run with no new facts adds 0. In the rehearsal, approving all 29 on a fake copy made 6 creates and 25 updates, and the next run proposed nothing.

**Final state of the real CRM:** I reviewed all 29 on December 18. I approved 28 and rejected 1, and every approved change was read back and confirmed. The CRM now has 127 accounts: 24 were edited and 6 were created. Its 35 active Bellhaven accounts match the website's 35 communities by name and zip. A run after the review added 0 proposals.

The one I rejected is Ashtabula. The proposal would have replaced a PO Box with the building's street address. The field is a billing address, a PO Box can be a real one, and the website does not say where the facility gets its mail.

## Choices and why

**Matching**
- An account matches a community when the street (number and name) and the zip are the same. "Street" and "St", "Northwest" and "NW" count as the same.
- If the address does not match, there is one fallback: same city and state, names at least 90% alike, and the phone or the administrator also matches. This finds the right account when its CRM address is wrong: Portsmouth has two zip digits swapped and Ashtabula has a PO Box.
- A name alone or a zip alone never matches. The CRM has an "Amberly Manor" in Colorado Springs; the website's is in Hudson, Ohio. They are different buildings, so the website one is a new account.
- Phone differences are shown as evidence but never proposed. The website cannot tell me which number sales should use.

**The ownership rule (SOP)**
- It lives in `sop.py` and is checked on every parent change, into Bellhaven and out of it.
- When a parent needs to change and the account has revenue and open AR both above zero, the old account is not edited at all. Only `chow_current_account` is set. Marietta and Tiffin get a new account under Bellhaven.
- The rule is about parent changes only. An account with revenue and open AR that is already under the right parent can still get a name or address fix.
- Before creating an account, the writer looks for one already at that address under the correct parent. Sandusky left the website and Millstone already has an account at its address, so the proposal links Sandusky to that account and creates nothing. The shared address suggests Millstone took over but does not prove it, so this one is a judgment call for the reviewer.
- Anything else is re-parented directly: Lima, Findlay, Zanesville, Kettering.

**Several accounts at one address**
- One survives. The order is: already under Bellhaven, then phone or administrator matches the website, then has billing history.
- A copy can only be marked a duplicate once its survivor is fit to point at. Before writing the link, the app re-reads the survivor and refuses if it is Inactive, is itself a duplicate, is linked elsewhere, is at another address, or is not under the expected parent. The app lists each survivor above its copies and says which to approve first.
- Kettering has three copies and none of those rules separates them. The tool keeps the Harborview copy, because the website says the whole Harborview group joined Bellhaven, and flags all three proposals as a judgment call.
- The losing copy gets `duplicate_of_account` and status Inactive, as the assignment says.

**Accounts that left the website**
- Missing from the website does not prove a sale. With no sign of a new owner, the proposal is status Needs Review with a note. No parent is guessed.

**Safety**
- The scraper reads the community count from the home page on each run. If a page fails, a field is missing, or the count is off, the run stops and proposes nothing.
- The CRM list must be complete. If the number of unique account ids does not equal the total the API reports, the run stops and proposes nothing.
- A blank name, street, administrator, phone or care offering on a community page also stops the run.
- Before writing, the app re-reads the account. If someone else changed it since the proposal was made, nothing is written and the proposal is flagged.
- After writing, the app reads the account back and shows field by field what landed. The API docs do not describe request bodies, so this is how an ignored field would be caught.
- A change of ownership is two writes. The id of the new account is saved as soon as it exists, and the old account is only linked once the new one has saved correctly. If anything fails, Retry finishes the same account and never creates another.
- A failed write stays in the queue until it is finished or rejected. A rejection can be undone with Reopen.
- Rehearsal runs on its own port, so a leftover rehearsal tab cannot reach the live app.

**Re-runs**
- Each proposal is stored with a fingerprint of its facts: the account ids and the values that would be written. The same proposal is never added twice, whether it is pending, approved or rejected. A rejected proposal comes back only if those facts change.
- Accounts already linked (`chow_current_account`) or marked duplicate are skipped, so an approved change of ownership is not later proposed as a duplicate.

**Schedule**
- A cron line on the reviewer's machine, not GitHub Actions. Decisions live in a local SQLite file. A cloud runner would start empty each day and its queue would never reach the review app.

## How to change a rule

The rules are in `settings.py`. The main example: to treat "Parkway" and "Pkwy" as the same street word, add one line to `STREET_WORDS`:

```python
"parkway": "pkwy",
```

Other one-line changes:

| To do this | Change |
|---|---|
| Send dropped accounts to Inactive | `DROPPED_STATUS = "Inactive"` |
| Accept slightly different street spellings | `STREET_NAME_MIN = 0.9` |
| Map a new care offering | add a line to `CARE_TYPE_MAP` |
| Prefer a different old owner in a tie | edit `PREFERRED_OLD_OWNERS` |

One rule is not in `settings.py`: the order used to pick a survivor is in `matcher.py` (the `rank` function in `match`).

Run `.venv/bin/python -m pytest -q` after a change, then `run.py`. The tests set their own rule values, so they stay green after any of these changes.

## Independent review

Before anything was approved, two other AI models each reviewed a copy of the project in a fresh session, with the saved data and a fake CRM but no access to the live one. Each worked out the right answers before looking at the queue.

- **Proposals:** one reviewer agreed with all 29. The other agreed with 27 and would hold two: Ashtabula (the PO Box may be a valid billing address) and Sandusky (the shared address does not prove a sale).
- **Bugs:** none in what the queue proposes. Seven in what happens around Approve, Reject and the next run: links written without checking the target, rejected duplicates returning, undecided proposals vanishing, retries after a partly saved write, rehearsal and live sharing a port, no way to undo a rejection, and blank website fields passing the scraper.
- **Fixes:** each bug got a failing test first, then the smallest fix. They also found overstated sentences in this README and the writeup, now corrected.

## Limits

- It handles Bellhaven only. The other parents in the CRM are read but never changed.
- Contacts are used as evidence only. A new account does not get the website administrator as a contact.
- A failed scrape waits for the next day. There is no retry within a run.
- An Inactive account that matches a live community is not re-activated.
- If an approved change is later undone in the CRM, the tool does not notice. The decision is on file, so it is not proposed again.
- If someone else adds an account for a building, under another parent, after a "new account" proposal was made, approving still creates one.
