"""Find the recipes a user can cook from the ingredients they already have (NUT-34).

Matching compares names, ignoring case and spaces at either end. A name the
user types also covers a longer recipe name that contains all of its words, so
"chicken" covers "chicken breast", and two names for the same USDA food cover
each other, so "egg" covers "eggs" (NUT-36). A recipe
Recipes with at least one matched ingredient are considered. Staples and spices
(ingredients with no USDA food) are never counted as missing or as used (NUT-36,
NUT-29). The five closest matches are returned.
An empty list of ingredients returns no recipes, since there is nothing to match.
"""

from .db import db
from .models import Ingredient, Recipe

MAX_RESULTS = 5

# Things almost every kitchen has, so nobody should have to type them. These are
# exact names on purpose: "pepper" must not cover "red pepper", and "water" must
# not cover "water chestnut".
STAPLES = {
    "salt",
    "sea salt",
    "kosher salt",
    "pepper",
    "black pepper",
    "water",
    "warm water",
    "oil",
    "vegetable oil",
    "olive oil",
    "extra virgin olive oil",
    "sugar",
}


def clean(name):
    """Return a name in lowercase, without spaces at either end."""
    return name.strip().lower()


def singular(word):
    """Return a word without its plural ending: "carrots" -> "carrot", "berries" -> "berry"."""
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def food_ids():
    """Return a dictionary from ingredient name to its USDA food ID.

    Names without a food (spices) are left out, so two spices never look alike.
    """
    rows = db.session.execute(db.select(Ingredient)).scalars()
    return {row.name: row.fdc_id for row in rows if row.fdc_id is not None}


def _matching_words(name):
    """Return singular words, treating the spaced spelling of eggplant as one word."""
    words = [singular(word) for word in name.split()]
    if words == ["egg", "plant"]:
        return {"eggplant"}
    return set(words)


def covers(mine, needed, foods):
    """Return whether an ingredient the user has counts as one a recipe needs.

    Both names are already clean, and `foods` comes from food_ids(). The names
    match when every normalized word in the user's ingredient is in the recipe's
    ingredient, or when both names point to the same USDA food.
    """
    if _matching_words(mine) <= _matching_words(needed):
        return True
    return mine in foods and foods[mine] == foods.get(needed)


def _skipped_names():
    """Return the names never counted as missing or used: staples and spices.

    Spices are ingredients with no USDA food (agreed at the Nov 17 standup).
    """
    spices = set(db.session.execute(
        db.select(Ingredient.name).where(Ingredient.fdc_id.is_(None))
    ).scalars())
    return STAPLES | spices


def _compare(recipe, have, foods, skip):
    """Return (used, missing) for one recipe: a count and a sorted list of names."""
    needed = {clean(item.name) for item in recipe.ingredients}
    missing = []
    used = 0
    for name in sorted(needed):
        if name in skip:
            continue
        if any(covers(mine, name, foods) for mine in have):
            used += 1
        else:
            missing.append(name)
    return used, missing


def missing_ingredients(recipe, have):
    """Return the names a recipe still needs from `have`, a list of names (NUT-74).

    Staples and spices are never missing, the same as in match_recipes().
    """
    have = {clean(name) for name in have if name.strip()}
    return _compare(recipe, have, food_ids(), _skipped_names())[1]


def match_recipes(have):
    """Return the closest recipes for `have`, a list of ingredient names.

    Each result is a dictionary with the recipe and the names of the
    ingredients it still needs: {"recipe": Recipe, "missing": [names]}.
    Recipes missing the fewest ingredients come first; among those, the one
    that uses more of the user's ingredients comes first, then by name.
    """
    have = {clean(name) for name in have if name.strip()}
    if not have:
        return []

    foods = food_ids()
    skip = _skipped_names()
    matches = []
    for recipe in db.session.execute(db.select(Recipe)).scalars():
        used, missing = _compare(recipe, have, foods, skip)
        # Staples don't count as used, or typing only "salt" would match a recipe
        # of salt plus two other things
        if used:
            matches.append((len(missing), -used, recipe.name, recipe, missing))

    matches.sort(key=lambda match: match[:3])
    return [
        {"recipe": recipe, "missing": missing}
        for *_, recipe, missing in matches[:MAX_RESULTS]
    ]
