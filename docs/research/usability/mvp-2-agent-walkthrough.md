# MVP 2 walkthrough by an AI agent (NF)

Part of NUT-52. This is not a session with a person. An AI agent ran the five tasks from [test-script.md](test-script.md) on MVP 2 (tag `mvp-2`, commit `c849e7c`) on Dec 11, 2026, then tried edge cases a tester might hit. It found problems before the human sessions (P10, P11 and later), so those sessions can focus on what only people can tell us: whether the app is clear and whether they would use it.

- **Participant:** none (AI agent)
- **Date:** 2026-12-11
- **Device and browser:** fresh local install from the README (SQLite, 40 seeded recipes, 318 ingredient names). Pages checked in a browser at desktop width and at phone width (375 px). Every form was also sent as a real HTTP request with a login cookie and CSRF token.
- **Run by:** NF, with an AI agent
- **Script version:** [test-script.md](test-script.md) as of Dec 11, 2026

## Tasks

The agent can't give an ease score or a fair time the way a person can, so those columns are left out.

| # | Task | Done (y/n) | Notes (hesitations, errors, wrong turns) |
|---|---|---|---|
| 1 | Sign up | y | Bad email and short password show clear messages inside the form. After sign-up you land on Log in ("Account created. Please log in."), not logged in. |
| 2 | Find something to cook from 5 ingredients | y | Typed "2 eggs, chiken; fresh basil, zucchini". The page said "We read: eggs, chicken, basil, courgettes", so typos and synonyms worked. The first result was Eggplant Adobo (bug 1). |
| 3 | Save a recipe | y | Save is on the results cards only. Opening a recipe gives a page with no Save button and no way back to the results (bug 2). Saved recipes and Remove work. |
| 4 | Add to My kitchen, find recipes from it | y | Adding with the type-ahead box works ("Added 4 ingredients."). "Find recipes" fills the search from the kitchen. A made-up name ("zzzqq") was accepted and then searched with, with no warning (bug 3). |
| 5 | Remove an item | y | "Removed rice." Clear. |

Other checks, all passed: empty search ("Enter at least one ingredient."), an unreadable name ("We couldn't read: zzz. Try another name for it."), the ingredient picker, typed and picked items together, delete account (wrong password keeps the account; right password deletes everything), 404 and 405 pages, an expired form, and phone width with no sideways scrolling.

## What a tester would likely say

These are predictions from what the agent saw, not quotes. Check them in the human sessions.

- "I said eggs, why is it giving me eggplant?" (task 2)
- "How do I get back to my results?" (task 3)
- "Where's the save button on this page?" (task 3)
- "There are so many checkboxes." (task 2, if they open the picker)
- "Why is this one first?" (task 2: results don't show how many of the ingredients you have)

## Problems found

| # | Problem | Task | Severity | Ticket |
|---|---|---|---|---|
| 1 | "egg" or "eggs" matches Eggplant Adobo and ranks it first, because "egg" is counted as covering "egg plants" | 2 | Medium | NUT-62 (#116) |
| 2 | Recipe page is a dead end: no Save button and no link back to results | 3 | Medium | NUT-63 (#117) |
| 3 | My Kitchen accepts names the app can't read and never says so | 4 | Medium | NUT-64 (#118) |
| 4 | "We read:" repeats duplicates ("chicken, chicken, chicken") | 2 | Low | NUT-65 (#119) |
| 5 | Four recipes have one long instruction paragraph (source data) | 3 | Low | none: source data, not a code fault |
| 6 | Sign-up says when an email already has an account | 1 | Low | none: noted only, low risk for a course project |

Severity follows the template. Nothing stopped the agent from finishing, so nothing is High. All four tickets were fixed for MVP 3.

## Ideas

Cosmetic changes for MVP 3, not yet decided:

- A search box on the picker, so it works like the My Kitchen type-ahead instead of 318 checkboxes.
- After a typed search the picker stays closed, so you can't see what is ticked; on a phone the picked list is a very long scroll.
- Show "You have X of Y" on each result, so the order makes sense.
- Tidy recipe amounts ("1 whole Garlic" in the list against "8 garlic cloves" in the steps; "2 tbs", "3 tbls" and "tablespoons" mixed).
- Links to Saved recipes and My kitchen on the home page for someone who is logged in.
- Clearer wording on the 405 page than "Please use the page's available options".

## Limits

- An agent doesn't get confused, bored or lost the way a person does, so this can't tell us whether the app is clear. P11's comment that search "wasn't as clearly explained in the app" is the kind of finding only people give.
- It ran on a local copy. The live site was still on older code on Dec 11, so a tester using the live site that day saw MVP 1 behaviour.

## Tickets created

- NUT-62: "Eggs" matches Eggplant Adobo and ranks it first
- NUT-63: Recipe page is a dead end: no Save button and no back link
- NUT-64: My Kitchen accepts names we can't read, and never says so
- NUT-65: "We read:" repeats duplicate ingredient names
