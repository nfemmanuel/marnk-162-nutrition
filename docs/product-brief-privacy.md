# Product brief: privacy

Anyone can use “What can I cook?” without signing up. An account lets you keep a kitchen list and bookmark recipes for your next visit.

## What we keep

| Data | Why we keep it |
| --- | --- |
| Account ID and email | The ID connects the account to its lists. The email, trimmed and lowercased, is the sign-in name. |
| Salted password hash | Lets us check the password at sign-in. We store only the hash. |
| Account creation time | The database records it, but no current feature reads it. We can drop it in a future schema change. |
| Account ID, recipe ID and time saved | Together these make a bookmark. The timestamp puts the newest saves first. Removing a bookmark leaves the shared recipe in place. |
| Account ID and ingredient name | My Kitchen remembers each ingredient until the user removes it. Each account has its own list. |

Two things sit outside those [database tables](../app_flask/nutrition/models.py). The session cookie keeps the user signed in and carries short messages. When someone removes a kitchen item, the confirmation currently puts its name in that cookie. The [search form](../app_flask/nutrition/templates/cook.html) puts typed ingredients in the page address. We have no search-history table, but the address can still appear in browser history, shared links and server logs.

## Rules for the MVP

- Ask for only email and password at registration. Use the signed-in account's ID whenever reading or changing its kitchen or bookmarks.
- Keep passwords, hashes, cookies, emails and ingredient lists out of logs. A route name, status code and elapsed time are enough for routine debugging. Move ingredient searches out of the URL, then check the host's request and referrer logs with a made-up ingredient. Use a generic confirmation when removing an item from My Kitchen.
- If we add allergy or dietary filters, apply them only to the meal search the user requested. A missing ingredient label can't tell us a meal is safe for someone with an allergy. Show estimates for nutrition and avoid medical advice.
- Leave weight goals, calorie targets, meal diaries and fridge photos out of this MVP. If we add personal recipes, purchase prices or barcode lookups later, decide which fields need saving and how users can remove them.
- Users can already remove individual bookmarks and kitchen items. [NUT-57](https://marnk-162.atlassian.net/browse/NUT-57) covers deleting an account, its bookmarks and its kitchen list together, and ending access from its sessions. Shared recipes and other users' lists must survive. Mention account deletion on the site once it works in the release.

## Proposed note for Register and Account

> We store your email and a password hash for sign-in, plus your saved recipes and My Kitchen list. We match ingredients here without sending them to food databases, but anyone with your search link can see what you typed.

[NUT-58](https://marnk-162.atlassian.net/browse/NUT-58) puts the reviewed note on both pages. [ADR-001](adr/001-data-source.md#6-what-the-food-data-providers-receive) records which requests leave the app.
