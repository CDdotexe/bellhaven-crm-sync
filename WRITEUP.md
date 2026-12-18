# Writeup

## My matching approach

1. **Same building?** Street number, street and zip match. If not, it needs the same city, nearly the same name, and a matching phone or administrator. A name or zip alone never counts.
2. **Is the owner changing?** If not, fix the name or address.
3. **Past revenue and an unpaid bill?** If both, keep the old account, use or create one under the new owner, and link them. If not, change the owner directly.
4. **Two accounts for one building?** Keep the one already under Bellhaven and mark the other as a duplicate.
5. **Gone from the website?** Flag it for review. That alone doesn't prove a sale.

Result: 29 proposals, 28 approved and 1 rejected. I rejected Ashtabula because a PO Box can be a real billing address. Kettering and Sandusky were judgment calls, because the evidence was thin.

## How I used AI

- Claude Code wrote the code. I directed it and made the decisions.
- It tested on a fake CRM. Only my clicks changed the real one.
- Two other AI models reviewed it and found bugs, which were fixed before I approved anything.
- I talked the proposals through with Claude as I reviewed them.

## What I'd build next

I'd map my review steps into a decision tree and automate the branches that always end the same way, like simple name fixes. Unpaid bills and judgment calls would still go to a person. I'd also add an alert for when the daily check fails, so someone knows that day.
