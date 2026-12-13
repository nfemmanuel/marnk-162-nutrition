"""Fetch and validate recipe ingredients and measures from TheMealDB."""

import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

BASE_URL = "https://www.themealdb.com/api/json/v1/1/search.php"
STEP_LABEL = re.compile(r"^(?:step\s*\d+[.:)]?\s*|\d+[.:)]\s+)+", re.I)
SEARCH_TERMS = (
    "chicken", "rice", "pasta", "beef", "fish", "salmon", "egg", "soup",
    "potato", "curry", "vegetarian", "lentil", "pork", "noodle", "bean",
    "cake", "salad", "bread", "lamb", "pie", "shrimp", "tofu",
)


def _web_url(value):
    """Return an optional HTTP(S) URL from an API field."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return value


def validate_meal(meal):
    """Normalize a TheMealDB recipe, or return None if mandatory data is missing."""
    if not isinstance(meal, dict):
        return None
    meal_id = str(meal.get("idMeal") or "").strip()
    name = str(meal.get("strMeal") or "").strip()
    if not meal_id.isdigit() or not name or len(name) > 120:
        return None

    ingredients = []
    seen = set()
    for index in range(1, 21):
        ingredient = str(meal.get(f"strIngredient{index}") or "").strip()
        amount = str(meal.get(f"strMeasure{index}") or "").strip()
        if not ingredient:
            if amount:
                return None  # Amount without an ingredient: inconsistent API record.
            continue
        if not amount or len(ingredient) > 120 or len(amount) > 100:
            return None
        if ingredient.casefold() in seen:
            return None
        seen.add(ingredient.casefold())
        ingredients.append({"name": ingredient, "amount": amount})

    if len(ingredients) < 2:
        return None

    instructions = []
    for line in (meal.get("strInstructions") or "").splitlines():
        line = STEP_LABEL.sub("", line.strip()).strip()
        if line and not line.isdigit():
            instructions.append(line)

    return {
        "name": name,
        "source": "TheMealDB",
        "source_id": meal_id,
        # An API lookup URL, not an unverified website permalink.
        "source_url": f"https://www.themealdb.com/api/json/v1/1/lookup.php?i={meal_id}",
        "image_url": _web_url(meal.get("strMealThumb")),
        "source_link": _web_url(meal.get("strSource")),
        "ingredients": ingredients,
        "instructions": instructions,
    }


def fetch_meals(term):
    """Call the free educational API using Python's standard library."""
    request = Request(
        BASE_URL + "?" + urlencode({"s": term}),
        headers={"User-Agent": "NUT-CS162-recipe-import/1.0"},
    )
    with urlopen(request, timeout=20) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected response for {term}")
    if data.get("meals") is None:
        return []
    if not isinstance(data["meals"], list):
        raise ValueError(f"Unexpected response for {term}")
    return data["meals"]


def download_recipes(target=40, fetch=None):
    """Collect a specified number of distinct, validated recipes."""
    if fetch is None:
        fetch = fetch_meals
    recipes = []
    seen_ids = set()
    seen_names = set()
    rejected = 0
    # Take one result per search term before taking a second from any term.
    groups = [fetch(term) for term in SEARCH_TERMS]
    for index in range(max(len(group) for group in groups)):
        for group in groups:
            if index >= len(group):
                continue
            recipe = validate_meal(group[index])
            if recipe is None:
                rejected += 1
                continue
            normalized_name = recipe["name"].casefold()
            if recipe["source_id"] in seen_ids or normalized_name in seen_names:
                continue
            recipes.append(recipe)
            seen_ids.add(recipe["source_id"])
            seen_names.add(normalized_name)
            if len(recipes) == target:
                return recipes, rejected
    raise ValueError(
        f"Only {len(recipes)} distinct valid recipes found (target {target}); "
        f"{rejected} invalid"
    )
