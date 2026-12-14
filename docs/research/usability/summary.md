# NUT-33 Usability testing across the MVPs

The team agreed to finish with the eight documented human sessions and skip a separate MVP 3 usability round. [GitHub issue #25](https://github.com/nfemmanuel/nut/issues/25) · [Jira ticket](https://marnk-162.atlassian.net/browse/NUT-33) · [Confluence summary](https://marnk-162.atlassian.net/wiki/spaces/SD/pages/47874049/NUT-33+Usability+testing+across+the+MVPs)

## Sessions and findings

| Release or session | Tasks | What happened | Write-up |
| --- | --- | --- | --- |
| MVP 1 · Alex · T1 and T2 | Work out what the app does, register, find a recipe from their own ingredients, save it, and find it again. | Both found the app's purpose unclear. T1 found typing ingredients slow and wanted cooking instructions. T2 got zero results from several ingredient lists and could not reach the save tasks. | [GitHub](mvp-1-alex.md) |
| Live app, revision unrecorded · Mark · P10 and P11 | Find a recipe from three ingredients, locate the first cooking step, and try creating an account and saving a recipe. | Both reported finding a recipe and its first step easily. P11 wanted clearer guidance on ingredient search. Both skipped account creation and saving. | [P10](p10-mk.md), [P11](p11-mk.md), [Confluence](https://marnk-162.atlassian.net/wiki/spaces/SD/pages/47153153/Nutrition+App+usability+testing+December+12+13+2026) |
| MVP 2 · NF · P12–P15 | Sign up, find a recipe from five ingredients, save it, find recipes from My Kitchen, and remove an ingredient. | The session summary reports difficulty finding recipes and navigating My Kitchen. Some testers stopped before the end. The detailed task table documents NF's follow-up checks. | [GitHub](p12-p15-nf.md) |

## What changed

- **Find a usable result.** Search now shows the closest recipes when an ordinary ingredient list falls short. Users can pick ingredient names instead of typing everything. [Closest results](https://github.com/nfemmanuel/nut/pull/111) · [Ingredient pickers](https://github.com/nfemmanuel/nut/pull/107)
- **Cook from the result.** Recipe details now include numbered steps when available, and users can save a recipe from its detail page and return to recipe search. [Full recipes](https://github.com/nfemmanuel/nut/pull/114) · [Save and back link](https://github.com/nfemmanuel/nut/pull/120)
- **Understand how search read the pantry.** Eggs and eggplant match separately, repeated names appear once in “We read,” and My Kitchen tells users when it cannot read a name. [Eggs and eggplant](https://github.com/nfemmanuel/nut/pull/123) · [Deduplication](https://github.com/nfemmanuel/nut/pull/121) · [My Kitchen feedback](https://github.com/nfemmanuel/nut/pull/140)
- **Find ingredients with less scrolling.** MVP 3 grouped the picker into categories and revised the home, search, and kitchen pages. [Category tabs](https://github.com/nfemmanuel/nut/pull/151) · [Redesign](https://github.com/nfemmanuel/nut/pull/133) · [MVP 3 release notes](https://github.com/nfemmanuel/nut/blob/main/docs/releases/mvp-3.md)

## MVP 3 deployment verification

The deployment check exercised sign-in, updating rice to two cups, finding a matching recipe, adding its two missing ingredients to To Buy, and signing out. This records which flows worked during deployment. The eight-session count comes from the human sessions listed above. [MVP 3 deployment verification](https://github.com/nfemmanuel/nut/issues/142#issuecomment-7712336022)
