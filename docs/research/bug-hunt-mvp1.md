# MVP 1 bug hunt results

A structured bug hunt checked `main` at tag `mvp-1` (commit 6df993f) in five areas: matching logic, security and login, data and seeding, pages, and tests, CI and deploy. Each finding was reproduced, then re-checked.

Result: 43 distinct findings. 38 confirmed (29 re-run, 9 confirmed by reading the code), 1 rejected, 4 not re-checked (all Low). Not checked: Docker, and the live PythonAnywhere site with its environment variables.

Fix first: F1, F2, F6. Next: F3, F4, F7, F8. Latent only (no page uses them yet): F12, F15, F25, F26, F35. Fix size: S under 30 min, M under 2 h, L more.

Fixes get their own tickets. Status as of Dec 3: F2 is being fixed in #83 (NUT-48), F28 and F9 in #78 (NUT-46), F8 in #79 (NUT-47). Everything else is open. The secret-key item (F1) was raised with Mark for the live site.

## Ranked findings

| Rank | ID | Title | Severity | Check | Area | Fix size | Status |
|---|---|---|---|---|---|---|---|
| 1 | F1 | Secret key falls back to "dev" | High | confirmed, re-run | auth, ops | S | Open |
| 2 | F2 | "carrot" does not match "carrots" | High | confirmed, re-run | matching | M | Being fixed in #83 (NUT-48) |
| 3 | F6 | Typed input not cleaned ("2 eggs", "eggs.", accents) | Medium | confirmed, re-run | matching | S | Open |
| 4 | F3 | requirements.txt has no versions | Medium | confirmed, read | ops | S | Open |
| 5 | F4 | No CSRF on POST forms | Medium | confirmed, re-run | auth, saved | M | Open |
| 6 | F5 | Typed staple ("pepper", "water") matches longer names | Medium | confirmed, re-run | matching | S | Open |
| 7 | F7 | Huge recipe id gives a 500 | Medium | confirmed, re-run | saved | S | Open |
| 8 | F8 | Bare Flask 404, 405 and 500 pages | Low | confirmed, re-run | routes | S | Being fixed in #79 (NUT-47) |
| 9 | F10 | No login attempt limit | Medium | confirmed, re-run | auth | M | Open |
| 10 | F19 | No size limits on email, password, request | Medium | confirmed, re-run | auth | S | Open |
| 11 | F9 | Login ignores `next` | Low | confirmed, re-run | auth | S | Being fixed in #78 (NUT-46) |
| 12 | F28 | Home shows Log in and Register when logged in | Low | confirmed, re-run | routes | S | Being fixed in #78 (NUT-46) |
| 13 | F27 | Email box emptied after a form error | Low | confirmed, re-run | auth | S | Open |
| 14 | F30 | Leftover `/hello` route and old README line | Low | confirmed, re-run | ops | S | Open |
| 15 | F14 | No test for default config, secret key, `fetch_meals` | Medium | confirmed, read | ops | M | Open |
| 16 | F13 | CI only on the tablet runner | Medium | confirmed, read | ops | S | Open |
| 17 | F11 | SQLite foreign keys off | Medium | confirmed, re-run | data | S | Open |
| 18 | F12 | Deleting a user or recipe leaves orphans; new rows reuse the id | Medium (latent) | confirmed, re-run | data | M | Open |
| 19 | F20 | Register reveals which emails exist | Low | confirmed, re-run | auth | S | Open |
| 20 | F22 | Cookie has no Secure or SameSite flag | Low | confirmed, read | auth, ops | S | Open |
| 21 | F21 | Logout does not cancel a copied cookie | Low | confirmed, re-run | auth | M | Open |
| 22 | F38 | Redeploy steps continue after failed tests | Low | confirmed, read | ops | S | Open |
| 23 | F37 | README test step run from the wrong folder | Low | confirmed, read | ops | S | Open |
| 24 | F29 | No `<html lang>`, head or body | Low | confirmed, re-run | routes | S | Open |
| 25 | F24 | Sort tie-break is case sensitive | Low | confirmed, re-run | matching | S | Open |
| 26 | F32 | One failed search term cancels the whole import | Low | confirmed, re-run | data | S | Open |
| 27 | F16 | Excel BOM crashes `seed-ingredients` | Low | confirmed, re-run | data | S | Open |
| 28 | F17 | Bad numbers in foods.csv accepted or traceback | Low | confirmed, re-run | data | S | Open |
| 29 | F18 | Other CSV mistakes end in a traceback | Low | confirmed, re-run | data | S | Open |
| 30 | F31 | Space around a CSV name never matches | Low | confirmed, re-run | data | S | Open |
| 31 | F15 | Units like "400g/14oz", "1 tbsp." not weighed | Low (latent) | confirmed, re-run | data | S | Open |
| 32 | F25 | Cups and spoons weighed as water | Low (latent) | confirmed, re-run | data | M | Open |
| 33 | F26 | Inventory treats extra spaces and accents as different | Low (latent) | confirmed, re-run | inventory | S | Open |
| 34 | F35 | `recipe_totals` crashes if a food row is gone | Low (latent) | confirmed, re-run | data | S | Open |
| 35 | F36 | Duplicate emails by case, duplicate ingredient rows | Low | confirmed, re-run | data | S | Open |
| 36 | F23 | Password rule is only a length check | Low | confirmed, read | auth | S | Open |
| 37 | F40 | One test passes when the data load fails | Low | confirmed, read | ops | S | Open |
| 38 | F42 | Docker runs the dev server as root | Low | confirmed, read | ops | M | Open |
| 39 | F33 | `seed-recipes` never updates existing recipes | Low | not re-checked | data | S | Open |
| 40 | F34 | `init-db` cannot change an existing table | Low | not re-checked | data | S | Open |
| 41 | F39 | Unclosed SQLite connections in tests | Low | not re-checked | ops | S | Open |
| 42 | F41 | Python version differs across CI, Docker, README | Low | not re-checked | ops | S | Open |
| 43 | F43 | Login timing shows if an email exists | Low | rejected | auth | - | Rejected |

## Top 8 in plain words

1. **F1 Secret key falls back to "dev" (High).** The app signs login cookies with `SECRET_KEY`, or "dev" when it is unset, and "dev" is public in the code. Docker never sets it. Anyone can sign a cookie that says "user 1" and the app lets them in with no password. Fix: remove the default so the app will not start without a key, set it in `docker-compose.yml`, and check the live PythonAnywhere setting. This was raised with Mark for the live site.

2. **F2 "carrot" does not match "carrots" (High).** A user types "carrot" and the recipe says "carrots". The matcher needs whole words, or both names in the ingredients table, and 80 of 318 names are plural only. So "carrots" counts as missing. Fix: also compare a singular form (drop a final "s" or "es"), with a test. Status: being fixed in #83 (NUT-48).

3. **F6 Typed input not cleaned (Medium).** The page splits only on comma and new line, and only trims and lowercases. So "2 eggs", "eggs." and "creme fraiche" match nothing, and the user sees "No recipes yet". Fix: split on `,` `;` and new line, then strip punctuation, a leading number and accents.

4. **F3 requirements.txt has no versions (Medium).** Every install takes the newest packages, and the redeploy runs `pip install -r` on the live site, so a new release can break it before Dec 14. Fix: pin the versions that pass now.

5. **F4 No CSRF on POST forms (Medium).** A bad page can post a hidden form to `/logout` or `/saved/<id>/remove`; the browser adds the cookie and the app obeys. Browser SameSite defaults block most of this, by luck. Fix: Flask-WTF `CSRFProtect` and a `csrf_token` field in each form; at least set `SESSION_COOKIE_SAMESITE="Lax"`.

6. **F5 Typed staple matches longer names (Medium).** The code says "pepper" alone must match nothing, but "pepper" is a word in "red pepper", so it returns Stuffed Peppers; "water" returns Stir Fry. Fix: in `covers`, a typed staple matches only an equal name.

7. **F7 Huge recipe id gives a 500 (Medium).** Posting to `/saved/99999999999999999999` makes SQLite raise `OverflowError`, and the user sees "Internal Server Error". Fix: `abort(404)` when the id is over 2^63 - 1 in both saved routes.

8. **F8 Bare error pages (Low).** A wrong URL or a direct visit to `/logout` shows a plain white page with no nav. Fix: error handlers for 404, 405 and 500 that render a page extending `base.html`. Status: being fixed in #79 (NUT-47).

## Rejected

- F43 login timing: not reproduced (87.2 ms for a known email, 87.8 ms for an unknown one). The email-exists leak is real and is counted as F20.

## Notes

- "potato" covering "potato starch" is by design; only the plural miss is a bug.
