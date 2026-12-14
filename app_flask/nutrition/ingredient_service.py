"""Read the ingredient catalogue shared by the recipe search and My Kitchen."""

from .db import db
from .models import Ingredient

INGREDIENT_CATEGORIES = (
    "Spices",
    "Meat",
    "Dairy",
    "Fruits",
    "Vegetables",
    "Fish",
    "Grains",
    "Legumes",
    "Fats, nuts, and seeds",
    "Other",
)


def list_ingredient_names():
    """Return ingredient names in alphabetical order."""
    return db.session.scalars(db.select(Ingredient.name).order_by(Ingredient.name)).all()


def group_inventory_items(names):
    """Group inventory names by catalogue category, sorting each group by name."""
    if not names:
        return []

    query = db.select(Ingredient.name, Ingredient.category).where(
        Ingredient.name.in_(names)
    )
    categories_by_name = dict(db.session.execute(query).all())
    grouped = {}
    for name in names:
        category = categories_by_name.get(name)
        if category not in INGREDIENT_CATEGORIES:
            category = "Other"
        grouped.setdefault(category, []).append(name)

    return [
        {"category": category, "items": sorted(grouped[category])}
        for category in INGREDIENT_CATEGORIES
        if category in grouped
    ]
