# Decision log: Clipboard take-home

Registered: Fri Dec 18, 2:58 AM CST  ·  DEADLINE: Fri Dec 25, 2:58 AM CST (7 days)  ·  Work: ~2 focused hours (log actual time honestly)

## What they're actually asking for
(In my own words, after reading everything. One bullet per deliverable.)
- Scrape every Bellhaven location (name, address, city, state, zip, care offerings).
- Match each to a CRM account: confident / needs a fix (wrong parent, old name) / new (no account) / gone from website.
- Local review app: proposal + evidence, approve or reject. Nothing writes without approval.
- Daily schedule config (cron or GitHub Actions). Re-runs never re-propose decided items.
- Follow the CHOW SOP when re-parenting (revenue AND AR > 0 → new account + chow_current_account on old).
- Actually approve the right changes: the corrected CRM is graded.
- ~2 min screen recording of reviewing (approve one, reject one, show it landing).
- Public repo + writeup (approach, how I used AI, what's next) + honest time.

## Assumptions
(Anything the instructions don't say that I had to guess.)
- 3:02 AM Dec 18 (Step 0): Website care words map to CRM care_type like this: "Short-Term Rehabilitation & Nursing" = Skilled Nursing, "Memory Support" = Memory Care, "Assisted Living" = Assisted Living. The CRM holds one care_type, the site can list two.
- 3:02 AM Dec 18: The API docs give no body layout for POST/PATCH. Assuming they take the same field names GET returns; to be confirmed on the first approved write, not by test writes.
- 3:02 AM Dec 18: Only Bellhaven-related accounts are in scope. The other ~75 accounts (Juniper Point, Stonebridge, 18 with no parent) are left alone.
- 3:08 AM Dec 18: REVERSED the earlier line about confirming the write body "on the first approved write" only. New rule: the review app reads every account back after writing and shows field by field what landed, and the write path is tested against a fake CRM first.
- 3:08 AM Dec 18: A site location listing two care offerings matches the CRM if care_type equals either one. Checked: no care_type mismatches exist today, so no care-type proposals are expected.
- 3:25 AM Dec 18: A new account gets the website phone, because it is the only phone we have. On existing accounts phone stays evidence only.
- 3:25 AM Dec 18: The CRM name should equal the website name exactly, so any difference in name is proposed as a fix (e.g. "of" vs "at" Sycamore Ridge).
- 3:25 AM Dec 18: "St" vs "Street" style differences are not written. A street is only proposed when it differs after abbreviations are evened out.

## Decisions
(time: what I chose / why / what I didn't choose)
- 3:02 AM Dec 18 (Step 0): Explored read-only first (GET only, no writes) before any build, per BRIEF. Plan waits for Coby's OK.
- 3:08 AM Dec 18: Coby switched the project to the newer BRIEF.md and CLAUDE.md (from the sibling folder). Where they differ from this folder's copies, the new ones win.
- 3:08 AM Dec 18: Hard rule: Claude never sends POST or PATCH to the live CRM, even to test. Live writes happen only when Coby clicks Approve. The write path is tested against a fake CRM.
- 3:08 AM Dec 18: Copied the new .gitignore and stopped tracking instructions/ (repo goes public). Also ignores private/, data/ and *.db.
- 3:08 AM Dec 18: Six outcomes instead of four buckets: no change, fix, change of ownership, new account, duplicate, no longer listed. Every location and every Bellhaven account lands in exactly one.
- 3:08 AM Dec 18: The SOP applies to moves out of Bellhaven too, and links to an existing account at the same address under the correct parent before creating one. So Sandusky links to the existing Millstone account.
- 3:08 AM Dec 18: Scraper fails closed: if any page fails or the total doesn't equal the number the site claims (35), the run stops and proposes nothing.
- 3:08 AM Dec 18: Phones are evidence only, never a proposed change, because the website can't tell us which phone is right for sales.

- 3:16 AM Dec 18: Coby OK'd the build with all three recommendations: Kettering survivor = the Harborview copy (flagged as a judgment call), old-owner copies at Monroe, Erie and Port Clinton become duplicates, and BRIEF.md, CLAUDE.md and REVIEW.md were replaced with the new versions.
- 3:16 AM Dec 18: Daily run is a cron line on this machine, not GitHub Actions. Decisions live in local SQLite, so a cloud runner would lose them and its queue would never reach the review app.
- 3:16 AM Dec 18: Matching compares the whole street (number and name) plus zip. A fallback matches on same city and name plus a matching phone or administrator, so a wrong zip (Portsmouth) or a PO Box (Ashtabula) still finds its account.
- 3:16 AM Dec 18: The expected community count is read from the home page on every run, never hard-coded.
- 4:41 AM Dec 18: CORRECTION to the three 3:16 AM lines above (cron line, street name plus fallback, count read from the home page): these three plan changes were suggested by a separate Claude session that checked the plan. Coby reviewed and approved them. An earlier draft of the writeup said Coby made them himself; that was wrong and is fixed.
- 3:25 AM Dec 18: Survivor order when accounts share an address: already under Bellhaven, then phone or administrator matches the website, then has revenue, then parent is Harborview. If only the last rule decides, the proposal is flagged as a judgment call.
- 3:25 AM Dec 18: An old-owner copy that has revenue AND open AR is linked with chow_current_account, never made Inactive. None exist in the data today; the rule is there so the SOP holds for extra copies too.
- 3:25 AM Dec 18: A Bellhaven account that left the website, has no billing history, and has a new owner's account at its address becomes a duplicate of that account. Re-parenting it would leave two accounts for one building. No case in the data today.
- 3:25 AM Dec 18: Accounts with chow_current_account or duplicate_of_account already set are skipped by the matcher. This is what keeps an approved change of ownership from coming back as a duplicate.
- 3:25 AM Dec 18: Each proposal has a fingerprint of its facts (kind, account, changes, action). Same fingerprint is never queued twice; a rejected one returns only when the fingerprint changes. Evidence such as phone is left out of the fingerprint on purpose.
- 3:25 AM Dec 18: The stale check compares every field of the account except updated_at with the copy saved when the proposal was made.
- 3:25 AM Dec 18: Added a rehearsal mode (app.py --rehearse, rehearse.py): real data copied into an in-memory fake CRM. This is how the write path was tested without touching the live CRM.
- 3:25 AM Dec 18: Libraries: requests, BeautifulSoup, Flask, pytest. SQLite from the standard library. No LLM calls in the pipeline.
- 3:25 AM Dec 18: Coby asked mid-build: the CRM list must be complete. If unique ids do not equal the API's total, the run stops with an error and proposes nothing. Test added.
- 5:30 AM Dec 18: While practicing, I could not tell what a "Needs Review" card was asking me. Each card now opens with a plain yes/no question, the facts that decide it, and what Approve and Reject each do. It never suggests an answer. Wording only; the proposals are unchanged.
- 5:45 AM Dec 18: REVERSED the "never suggests an answer" part. I asked for my own review steps on each card, the evidence split into decides it / backs it up / weak clue, and a suggested answer with a confidence level. The suggestion comes from fixed rules, not an AI, and weak spots are labeled "Judgment call." It sits below the evidence so the reviewer reads that first, and nothing is written without a click.
- 5:55 AM Dec 18: Added "Before you click, check this yourself" to each suggestion, with the real values to compare and a link to the website page. A suggestion is only useful if the reviewer can tell when it is wrong.

## Data problems found
- 3:02 AM Dec 18: Home page says 35 communities, directory lists 34. Bellhaven Meadows of Findlay is linked only from the home page "New this year" notice, so the scraper must follow home page links too.
- 3:02 AM Dec 18: Directory page 4 silently repeats page 3, so paging must stop when there is no Next link, not on an error.
- 3:02 AM Dec 18: CRM = 121 accounts: 6 parent accounts + 115 facilities. 29 facilities sit under the Bellhaven parent (0015QAPLGS3FVYEEEM).
- 3:02 AM Dec 18: Old or variant names on 7 Bellhaven accounts at the right address (e.g. Riverbend Manor Care Center, Chesterton Senior Commons, Sunny Acres Retirement Home, "Health Care Center" vs "Healthcare Centre").
- 3:02 AM Dec 18: Address problems: Ashtabula has a PO Box instead of the street; Portsmouth zip is 45626, site says 45662 (digits swapped). Many others differ only by St/Street, W/West, NW/Northwest.
- 3:02 AM Dec 18: Wrong parent on 6 website locations: Lima (Harborview), Findlay (no parent), Zanesville (Cedar Trail), Kettering (3 accounts, none under Bellhaven), Marietta and Tiffin (Cedar Trail, both have revenue AND open AR, so the CHOW rule applies).
- 3:02 AM Dec 18: Same-address duplicates: Owosso x2 (both Bellhaven), Kettering x3, plus old-owner copies at Monroe (x2), Erie and Port Clinton.
- 3:02 AM Dec 18: Under Bellhaven but not on the website: Alliance, Coldwater, Sandusky. Sandusky has revenue AND open AR, and a "Millstone Care of Sandusky" account already exists at the same address.
- 3:02 AM Dec 18: Look-alike traps: CRM "Amberly Manor" is in Colorado Springs (site's is Hudson, OH); "Union Square Senior Living" shares a zip with Bellhaven at Union Square but is a different street; "Maplewood Senior Care Center" likewise. Name alone or zip alone must never match.
- 3:02 AM Dec 18: CRM phone differs from the website on about half of the matched accounts, so phone is supporting evidence only, never required.

## Results
(Numbers: records handled, duplicates found, errors, tests passed.)
- 3:25 AM Dec 18: Scraper: 35 communities, equal to the home page's own count. CRM: 121 accounts, 67 contacts.
- 3:25 AM Dec 18: Outcomes: 16 no change, 13 fix, 3 change of ownership, 4 new account, 7 duplicate, 2 no longer listed = 29 proposals, the same as the Step 0 forecast.
- 3:25 AM Dec 18: Judgment calls flagged: the 3 Kettering proposals.
- 3:25 AM Dec 18: Second real run added 0 proposals (queue still 29 pending).
- 3:25 AM Dec 18: Rehearsal on a fake copy of the real data: 29 approved, 6 creates and 25 updates, next run proposed 0.
- 3:25 AM Dec 18: 56 tests pass. None use the network.
- 3:25 AM Dec 18: Live CRM checked after the build: 121 accounts, none created or edited by us. No POST or PATCH has been sent.
- 3:25 AM Dec 18: Approved / rejected on the real CRM: not yet. Waiting for the independent review and Coby's decisions.
- 4:29 AM Dec 18: After the review fixes: 90 tests pass. Rehearsal on a fake copy: 29 approved, 6 creates and 25 updates, next run proposed 0.
- 4:29 AM Dec 18: Live queue rebuilt from scratch (it held no decisions). Same 29 actions as before the fixes, compared one by one. Second run added 0. Live CRM still untouched: 121 accounts, none created or edited by us.
- 7:00 to 7:32 AM Dec 18: Live review done. 28 approved, 1 rejected (Ashtabula, PO Box kept). Every write was read back and confirmed.
- 7:36 AM Dec 18: Checked the live CRM: 127 accounts, 24 edited, 6 created. 35 active Bellhaven accounts match the website's 35 by name and zip. A new run added 0 proposals.

## Review findings
- 4:28 AM Dec 18: Two other AI models each reviewed a copy of the project in a fresh session (saved data and fake CRM only, no live access). Each worked out the answers before opening the queue.
- 4:28 AM Dec 18: Proposals: one reviewer agreed with all 29. The other agreed with 27 and would hold Ashtabula (the PO Box may be a valid billing address) and Sandusky (a shared address does not prove a sale). The queue was left as it is; Coby decides those two in the app.
- 4:28 AM Dec 18: Bug 1, fixed: a duplicate could be approved while its survivor was rejected, leaving Kettering with no Bellhaven account. The writer now re-reads the account it points at and refuses if it is Inactive, a duplicate, linked elsewhere, at another address or under the wrong parent. The proposal stays open and says what to approve first.
- 4:28 AM Dec 18: Bug 1 also: a new account that did not save correctly is never linked to. Survivors are listed above their copies, and the rehearsal approves in that order.
- 4:28 AM Dec 18: Bug 2, fixed: rejected Kettering duplicates came back after the survivor was renamed. Fingerprints now use account ids and the values to be written, not display text.
- 4:28 AM Dec 18: Bug 3, fixed: an undecided proposal stayed hidden if a fact changed and changed back. A superseded proposal now reopens when a run makes it again.
- 4:28 AM Dec 18: Bug 4, fixed: partly saved writes. The id of a created account is saved at once and a retry finishes that account. Our own earlier write is not treated as someone else's edit. A failed proposal is never hidden by a later run.
- 4:28 AM Dec 18: Bug 4, my addition: if a create succeeds but the reply has no id, the create is never sent a second time. The app asks for the account to be found in the CRM first. The real API's reply shape is unproven, so this could matter on the first click.
- 4:28 AM Dec 18: Bug 5, fixed: rehearsal now runs on port 8791, so a leftover rehearsal tab cannot reach the live app on 8790.
- 4:28 AM Dec 18: Bug 6, fixed: a Reopen button puts a rejected proposal back to pending.
- 4:28 AM Dec 18: Bug 7, fixed: a blank name, street, administrator, phone or care badge stops the run. The matcher checks again as a second guard.
- 4:28 AM Dec 18: Item 8, fixed: tests set their own rule values (tests/conftest.py) and read status words from settings. Checked by changing eight settings one at a time; all 90 tests stay green.
- 4:28 AM Dec 18: Item 9, fixed: README and writeup corrected (SOP applies to parent changes only, fallback wording, survivor order lives in matcher.py, the $1,000 AR example removed, Kettering and Sandusky explained, cron line creates data/).
- 4:28 AM Dec 18: Not fixed, by decision: noticing an approved change later undone in the CRM, and spotting an account someone else added after a proposal was made. Both are listed under limits.
- 4:28 AM Dec 18: Every bug got a failing test first (25 of the 28 new tests failed before the fix). Also re-ran the reviewers' reproduction script and 400 random approve/reject orders on the fake CRM: no wrong links, nothing re-proposed.

## What I'd do next with more time
- Add the website administrator as a contact on new accounts.
- Alert someone when a run stops (scrape or CRM list incomplete).
- Let the reviewer choose a different survivor on a judgment call from inside the app.
- Keep scrape history, to tell "left the site today" from "gone for a month".
- Re-activate an Inactive account that matches a live community.
- Retry a failed page once before stopping the run.
- Notice when an approved change is later undone in the CRM.
- Check every parent, not only Bellhaven, for an existing account before creating a new one.
