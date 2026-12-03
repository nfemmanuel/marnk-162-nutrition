# MVP 1 usability tests (Alex)

Two people outside Minerva tried the deployed MVP 1 (tag `mvp-1`). Part of NUT-33; this is NUT-45.

## Tasks

1. Look at the home page and say what the app does.
2. Register.
3. Find a recipe from what's in your fridge.
4. Save it.
5. Find it again.

After the tasks: would you use it, and what would you add?

## T1

- **When:** 2 Dec 2026. T1 talked through the tasks; the notes below are translated from Russian.
- **Tester:** not a Minervan.

### What happened

| Task | Result | What T1 said |
|---|---|---|
| 1. What the app does | Partly | Guessed it "helps you build your diet", but wasn't 100% sure. |
| 2. Register | Done | No problems mentioned. |
| 3. Find a recipe | Done, with effort | Typing ingredients by hand was the most annoying part. Remembering everything you have from scratch is slow. |
| 4. Save it | Done | No problems mentioned. |
| 5. Find it again | Done | No problems mentioned. |

**Would you use it?** Yes: "it's a good idea", though it could be more convenient.

**What would you add?**
- The recipe itself: how to cook it, not only the ingredients.
- A link to the original source ("the recipe was taken from here").
- Pictures (T1 knew rights could be a problem).
- Recipes from more recipe sites.

### What went wrong

- **The home page doesn't say clearly what the app is for.** T1 guessed close, but not with confidence.
- **Typing ingredients is slow.** T1 wanted to pick them from a list, because seeing names helps you remember ("right, I have tomatoes, cucumbers, but no rice"). T1 also saw the catch: there are many foods.
- **A recipe without steps isn't usable.** Results show ingredients only, so T1 couldn't cook from them.

## T2

- **When:** 3 Dec 2026. T2 talked through the tasks; the notes below are translated from Russian.
- **Tester:** not a Minervan.

### What happened

| Task | Result | What T2 said |
|---|---|---|
| 1. What the app does | No | "Something to do with nutrition." From the "What can I cook?" link T2 expected a page of recipes, not a place to type their own food. |
| 2. Register | Done | No problems mentioned. |
| 3. Find a recipe | Failed | Tried several times, last with "chicken onion rice". Every time the page said "No recipes yet for those ingredients." |
| 4. Save it | Not possible | No recipe to save. |
| 5. Find it again | Not possible | Nothing saved. |

**Most annoying moment:** not getting any recipe. After that, still not being sure what the site is for.

**Would you use it?** Probably not: "you can just ask ChatGPT".

**What would you change?** The wording of "What can I cook?". Something short like "type what you have, get a recipe".

### What went wrong

- **Ingredients separated by spaces find nothing.** The box splits only on commas and new lines (`cook.py`), so "chicken onion rice" is one ingredient called "chicken onion rice", and nothing matches it. The placeholder shows commas, but T2 didn't notice them. This is the biggest problem: T2 never reached a recipe.
- **"What can I cook?" doesn't explain the page.** T2 expected a list of recipes, not a box to type their own food.
- **The purpose of the app is unclear**, the same as for T1.
- **Why use this over ChatGPT?** T2 didn't see a reason. The app needs to show what it does better, for example using what's already saved in My Kitchen.

## What we'll change

| Finding | Seen in | Change | Ticket |
|---|---|---|---|
| Spaces between ingredients find nothing | T2 | Also split on spaces when there are no commas, or tell the user to use commas when nothing matches | TODO (new ticket, close to bug hunt F6) |
| Purpose unclear; "What can I cook?" misread | T1, T2 | One line on the home page saying what the app does, and clearer wording for the link and page title | TODO (new ticket) |
| Typing ingredients is slow | T1 | Suggest names from the `ingredients` table while typing, or a pick list of common items | TODO (new ticket) |
| No cooking steps, source or picture | T1 | Show steps, the source link and the photo | NUT-49 (Full recipes) |
| "Why not just ask ChatGPT?" | T2 | Bring to standup: what does the app do that a chat can't (saved kitchen, saved recipes)? | Standup |
