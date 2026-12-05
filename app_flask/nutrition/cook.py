"""Find recipes from typed ingredients or the logged-in user's kitchen."""

import re

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from .inventory_service import list_inventory_items
from .matching import match_recipes
from .saved_service import saved_recipe_ids


cook_bp = Blueprint("cook", __name__)


def render_cook_page(text="", results=None, empty_message=None, from_inventory=False):
    """Render the search form and results with the current user's saved recipes."""
    saved_ids = saved_recipe_ids(current_user.id) if current_user.is_authenticated else set()
    return render_template(
        "cook.html",
        text=text,
        results=results,
        empty_message=empty_message,
        saved_ids=saved_ids,
        from_inventory=from_inventory,
    )


@cook_bp.route("/cook")
def cook():
    """Show the search form and match any ingredients submitted through it."""
    text = request.args.get("ingredients")
    if text is None:
        return render_cook_page()

    have = [name.strip() for name in re.split(r"[,\n]", text) if name.strip()]
    if not have:
        return render_cook_page(text=text, empty_message="Enter at least one ingredient.")
    return render_cook_page(text=text, results=match_recipes(have))


@cook_bp.route("/cook/inventory")
@login_required
def cook_from_inventory():
    """Find matches using the ingredients saved by the logged-in user."""
    have = list_inventory_items(current_user.id)
    if not have:
        return render_cook_page(from_inventory=True)
    return render_cook_page(
        text=", ".join(have), results=match_recipes(have), from_inventory=True
    )
