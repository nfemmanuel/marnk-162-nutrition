# nut. product requirements

MVP 3 · 14 December 2026 · [NUT-66](https://marnk-162.atlassian.net/browse/NUT-66) · [Release notes](releases/mvp-3.md)

## Who we build for

A home cook opens the fridge and wants to find something they can make tonight. They should be able to try a few ingredients, see which recipe comes closest and decide whether a shopping trip is worth it. Anyone can search. An account lets a returning cook keep their kitchen, shopping list and saved recipes between visits.

## Why the product changed

In [round one interviews](research/interviews/synthesis.md), all five people asked about updating a food tracker after cooking said they would stop. We kept ingredient entry optional between visits and left meal diaries, automatic stock deductions and calorie goals outside this release.

[MVP 1 testers](research/usability/mvp-1-alex.md) ran into two different dead ends. One found a dish without cooking steps. Another entered several ordinary fridge lists and got no results. MVP 2 added full instructions and closest matches. That left a practical question for MVP 3. Once a cook chooses a near match, how can they tell what to buy?

[P11](research/usability/p11-mk.md) completed the search but found it the least clear task. The [automated MVP 2 walkthrough](research/usability/mvp-2-agent-walkthrough.md) also exposed an egg versus eggplant mismatch and a missing Save action on recipe pages. These findings guided the changes below. We still need to observe people using the new flow.

## What MVP 3 must do

| Task | Acceptance check |
| --- | --- |
| Find ingredients on a phone | Switch between category tabs without losing selections. Combine picked and typed names. Show each recognized ingredient once, flag unreadable input and keep eggs distinct from eggplant. |
| Choose a recipe | Show photos and original source links when available. Open a result, read the steps, save it while signed in and return to the search. |
| Check what is missing | Use the search ingredients for recipe marks when present. Otherwise use the signed-in kitchen. A direct visit with an empty kitchen shows no marks. |
| Keep a kitchen list | Group items in picker order. Allow the user to add, change or clear an amount. Match by ingredient name even when an amount is missing. |
| Shop for a recipe | Compare against My Kitchen even when the search used different ingredients. Add missing items to To Buy once. Marking an item bought moves it into My Kitchen and combines compatible amounts. |
| Understand account data | Explain storage on Register and Account. Let users delete their account and associated lists while preserving other users’ data. |

## Limits and next test

A match means the ingredient is present. It cannot guarantee the cook has enough. The starter catalogue contains 40 recipes, so a close match can still require several purchases.

Ask a new tester to find dinner from three ingredients, save a recipe, add missing items to To Buy and move one purchase into My Kitchen. Record where they need help and whether they can find the saved recipe on a return visit. Neither [P10](research/usability/p10-mk.md) nor [P11](research/usability/p11-mk.md) tried saving a recipe.
