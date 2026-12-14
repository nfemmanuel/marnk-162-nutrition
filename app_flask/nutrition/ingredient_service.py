"""Read the ingredient catalogue shared by the recipe search and My Kitchen."""

from .db import db
from .models import Ingredient


CATEGORIES = (
    "Vegetables", "Fruit", "Meat & fish", "Dairy & eggs",
    "Grains & pasta", "Pantry & baking", "Spices & sauces",
)


def ingredient_categories():
    """Map each catalogue name to its category in alphabetical name order."""
    query = db.select(Ingredient.name, Ingredient.category).order_by(Ingredient.name)
    return dict(db.session.execute(query).all())


def list_ingredient_names():
    """Return ingredient names in alphabetical order."""
    return db.session.scalars(db.select(Ingredient.name).order_by(Ingredient.name)).all()


def ingredient_emojis():
    """Map catalogue names to their stored emojis."""
    query = db.select(Ingredient.name, Ingredient.emoji).where(Ingredient.emoji.is_not(None))
    return dict(db.session.execute(query).all())
