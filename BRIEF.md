# Builder brief

Read `CLAUDE.md` and `instructions/assignment.md` first. The CRM token and URLs are in `.env`.

## Goal
Keep the CRM right about which facilities Bellhaven Senior Living owns. Every day: read their website, compare it with the CRM, and propose corrections with evidence. A person approves or rejects each one, and only approved ones are written.

The graded result is the corrected CRM, so a wrong write is worse than a missed one.

## Start here, then stop
Explore with GET requests only. Show me what you found in the data, which proposals you expect and how many of each kind, and a short plan. Wait for my OK before building.

## What done looks like

**Scraper**
- Gets every community, including any that the site mentions outside the main directory. Check the total against the number the site claims.
- If a page fails or the total looks wrong, the run stops and proposes nothing. A broken scrape must never look like "Bellhaven sold 20 buildings."

**Matcher**
- Address is the strongest evidence. A name alone or a zip alone is never a match.
- Every location and every account under Bellhaven ends up in exactly one outcome: no change, fix, change of ownership, new account, duplicate, or no longer listed.
- When several accounts share one address, pick one survivor and say why. If the evidence doesn't favor one, say that too, so the reviewer knows it's a judgment call.
- Differences I can't judge from the website, like phone numbers, are shown as evidence and not proposed as changes.

**Ownership rule (the SOP)**
- Applies to every parent change, both into Bellhaven and out of it.
- Revenue above 0 AND open AR above 0: the old account keeps its parent, name, status, and everything else. Only `chow_current_account` changes.
- Before creating the new account, check whether one already exists at that address under the correct parent. If so, link to it instead of creating a duplicate.
- Anything else: re-parent directly.
- Cover each combination of revenue and AR with a test.

**Accounts no longer on the website**
- Missing from the website doesn't prove a sale. With no sign of a new owner, propose `Needs Review` with a note. Don't guess a parent.

**Review app**
- Runs locally. Each proposal shows current value, proposed value, the evidence, revenue and AR, and a one-line reason in plain English. Approve and Reject buttons, and a way to filter by type.
- Before writing, re-read the account. If it changed since the proposal was made, don't write; flag it.
- After writing, read it back and show whether it landed. The API docs don't describe request bodies, so this is also how we find out if a field was ignored.
- A change of ownership takes two writes. If the second fails, a retry must finish the job without creating a second account.

**Daily runs**
- A second run with no new facts proposes nothing, including after approvals have landed and after rejections.
- A rejected proposal comes back only if the underlying facts change.
- Include the cron line or GitHub Actions file.

**Files**
- One settings file with the rules I might be asked to change live: match strictness, the care type mapping, the SOP thresholds, and what happens to accounts that drop off the site.
- `README.md` for a hiring manager: what it does, how to run it, results, choices and why.
- `WRITEUP.md`, under a page: matching approach, how AI was used, what I'd build next.

## Keep it small
Plain rules, no AI calls inside the pipeline. Python, SQLite, and a simple local web page are plenty. The assignment says a fast, sound answer beats a slow, perfect one. Put extra ideas in `NOTES.md`.
