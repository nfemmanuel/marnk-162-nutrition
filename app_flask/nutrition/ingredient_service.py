"""Read the ingredient catalogue shared by the recipe search and My Kitchen."""

from .db import db
from .matching import clean
from .models import Ingredient
from .reading import key as ingredient_key


CATEGORIES = (
    "Vegetables", "Fruit", "Meat & fish", "Dairy & eggs",
    "Grains & pasta", "Pantry & baking", "Spices & sauces",
)


def ingredient_categories():
    """Map each catalogue name to its category in alphabetical name order."""
    query = db.select(Ingredient.name, Ingredient.category).order_by(Ingredient.name)
    return dict(db.session.execute(query).all())


def group_inventory_items(items, categories):
    """Keep the kitchen's alphabetical order within each nonempty picker category."""
    groups = {category: [] for category in (*CATEGORIES, "Other")}
    for item in items:
        category = categories.get(item.name)
        groups.get(category, groups["Other"]).append(item)
    return {category: rows for category, rows in groups.items() if rows}


def ingredient_emojis(names):
    """Return stored emojis, including singular or plural variants in names."""
    query = (
        db.select(Ingredient.name, Ingredient.emoji)
        .where(Ingredient.emoji.is_not(None))
        .order_by(Ingredient.name)
    )
    emojis = dict(db.session.execute(query).all())
    by_ingredient_key = {ingredient_key(name): emoji for name, emoji in emojis.items()}
    for name in names:
        name = clean(name)
        if name in emojis:
            continue
        emoji = by_ingredient_key.get(ingredient_key(name))
        if emoji is not None:
            emojis[name] = emoji
    return emojis
