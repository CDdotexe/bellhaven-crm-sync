# Bellhaven CRM ownership sync

Take-home for Clipboard Health's Sales Operations Analyst role. The full assignment is in `instructions/assignment.md`; it wins over anything here.

Coby directs this project and owns the decisions. Claude Code writes the code. Coby will demo it live for 45 minutes and make a small change on the spot, so it has to stay small enough for him to explain.

## Hard rules
- **Never write to the live CRM yourself.** No POST or PATCH to the real API from you, including to test. The only live writes come from Coby clicking Approve in the review app. Test the write path against a fake CRM.
- **The token stays in `.env`.** It also appears inside the workspace and CRM browser URLs, so never print or commit those URLs.
- **Don't open `private/`.** It holds an independent check of the data, used in the final review and kept out of this repo. Reading it early would spoil that check.
- This repo goes public. Write every tracked file as if Clipboard will read it.

## Decision log
Keep `NOTES.md` current without being asked: one or two sentences for each choice, assumption, or data problem, with the time. Mark reversed decisions REVERSED instead of deleting them.
