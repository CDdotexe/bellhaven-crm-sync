# Reviewer brief

Paste into a fresh Claude Code session in this folder, after the build and **before Coby approves anything**.

You didn't build this. Find what's wrong before it reaches the CRM. Read `instructions/assignment.md`, then the code. Don't fix anything, and don't write to the live CRM.

1. **Proposals.** Work out from the website and CRM what should change, then compare with the app's queue. After that, open `private/expected.md` and compare all three. Explain every difference. That file can be wrong too.
2. **Ownership rule.** Check every proposal that changes a parent against the account's revenue and AR. Confirm that an account with both is left alone except for `chow_current_account`.
3. **Second run.** Using the fake CRM: run, approve some, reject some, run again. Nothing already decided comes back.
4. **Failures.** Website down, a page missing, the API failing halfway through a change of ownership, an account edited after the proposal was made.
5. **Requirements.** Go through the assignment line by line: met, partly met, or missing, with proof.
6. **Public repo.** No token anywhere, including git history and URLs. The README steps work from a clean copy.
7. **Walkthrough.** Name the three things Coby would find hardest to explain, and try one settings change.

Report the problems in order of importance, and keep it short.
