"""Read the ingredient catalogue shared by the recipe search and My Kitchen."""

from .db import db
from .models import Ingredient


def list_ingredient_names():
    """Return ingredient names in alphabetical order."""
    return db.session.scalars(db.select(Ingredient.name).order_by(Ingredient.name)).all()
