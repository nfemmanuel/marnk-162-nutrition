# nut. MVP 3 — 14 December 2026

Find a recipe, see what is missing and build a shopping list from it.

- Browse ingredients by category, keep selections across tabs and scan items by emoji. Search now distinguishes eggs from eggplant and lists each recognized ingredient once.
- Open a recipe to see its photo and source when available, check ingredient marks, save the dish or return to results.
- Group My Kitchen by category and record optional amounts. Add missing ingredients to To Buy and move purchases back into My Kitchen.
- Read how account data is used from Register or Account.

Recipe matching checks names only. To Buy uses the saved kitchen even if you searched with a different list.

Upgrade an existing installation by following the README deployment steps. Run init-db, seed-recipes and seed-ingredients before reloading the app. Keep the existing database.

Verification on 0894c61: 265 tests passed. A fresh Docker Compose start loaded 40 recipes and 318 ingredient names. The home page and an egg search both returned successfully.
