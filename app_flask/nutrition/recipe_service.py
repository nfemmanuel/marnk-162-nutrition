"""Queries for public recipe details."""

from .db import db
from .models import Recipe


def get_recipe(recipe_id):
    """Return a recipe by ID, or None when it does not exist."""
    return db.session.get(Recipe, recipe_id)
