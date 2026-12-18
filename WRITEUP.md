# Writeup

## Matching approach

Address is the strongest evidence. A community matches a CRM account when the street number, street name and zip agree, after evening out abbreviations such as "Street" and "St". One fallback is allowed: same city and state, names at least 90% alike, and a matching phone or administrator. It found two accounts whose CRM address was wrong (a swapped zip in Portsmouth, a PO Box in Ashtabula). A name alone or a zip alone is never a match, which kept apart look-alikes such as an "Amberly Manor" in Colorado.

Every community and every Bellhaven account ends in one outcome: no change, fix, change of ownership, new account, duplicate, or no longer listed. On the sandbox that gave 16 with no change and 29 proposals. I approved 28 and rejected 1, Ashtabula: the change would have replaced a PO Box in a billing address, and the website does not show that the PO Box is wrong. The 35 active Bellhaven accounts now match the 35 communities on the website.

Every parent change passes through one small SOP function. If the account has revenue and open AR, it is left exactly as it is and only `chow_current_account` is set. Before creating the replacement, the tool looks for an account already at that address under the correct parent and links to that.

Two proposals are judgment calls:

- **Kettering.** Three accounts share the address and none has revenue, a matching phone or the website administrator. The tool keeps the Harborview copy, because the website says the whole Harborview group joined Bellhaven but only "select" Cedar Trail communities did. That is weak evidence, so all three proposals are flagged.
- **Sandusky.** It left the Bellhaven website and Millstone has an account at the same address. That suggests Millstone took over but does not prove it. I approved linking the old account to the existing Millstone one, because the old account stays untouched and creating another would make a duplicate.

The graded result is the CRM, so I treated a wrong write as worse than a missed one. The run stops if the scrape or the CRM list is incomplete. The app re-reads an account before writing, checks any account it would point at, and reads the result back.

## How I used AI

Claude Code wrote all of the code. My part was direction, checking and decisions.

- **Explore first.** Read-only requests and a report before any code. That surfaced the 35th community, linked only from the home page.
- **Check the plan.** Before any code, a separate Claude session checked the plan and suggested three changes: a local cron line in place of GitHub Actions, because decisions live in local SQLite; street name plus a fallback in the match; and reading the expected count from the home page each run. I reviewed and approved all three.
- **Hard limit.** The AI could not write to the live CRM, even to test. It built a fake CRM for that. Every live write is my click. I practiced on that fake CRM first, and what confused me there became the question and checklist on each card.
- **Independent review.** Two other AI models each reviewed a copy in a fresh session. One agreed with all 29 proposals; the other would hold Ashtabula and Sandusky. Neither found a wrong proposal. Both found bugs around approving and re-running, such as a duplicate being linked to a survivor I had rejected. Each bug was fixed test first.
- **During the review.** I talked the proposals through with Claude while I worked the queue. The approvals and the rejection were my decisions.
- **Decision log.** `NOTES.md` records each choice with a time.

## What I'd build next

My first step would be to map the review as a decision tree. Working the queue by hand showed me that most proposals follow the same few questions: is it the same building, is the owner changing, and is there both past revenue and an unpaid bill? I would write out every branch, mark which ones always end in the same answer, and automate those first.

- **Clear-cut branches** (same address, same owner, only the name is out of date) could be approved automatically, once the tool's suggestions have matched a reviewer's decisions for long enough to trust them. Each one would be logged and easy to undo.
- **Anything involving an unpaid bill, a judgment call or weak evidence** would still go to a person.
- **Every rejection** would be used to correct the tree.

After that:

- Notice when an approved change is later undone in the CRM.
- Check all parents for an existing account before creating a new one.
- Add the website administrator as a contact on new accounts.
- Alert someone the same day when a run stops.
- Let the reviewer pick a different survivor on a judgment call.
