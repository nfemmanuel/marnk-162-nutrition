"""Public recipe detail pages."""

from flask import Blueprint, abort, render_template, request
from flask_login import current_user

from .inventory_service import list_inventory_items
from .matching import missing_ingredients
from .recipe_service import get_recipe
from .saved_service import saved_recipe_ids


recipes_bp = Blueprint("recipes", __name__)


@recipes_bp.route("/recipes/<int:recipe_id>")
def detail(recipe_id):
    """Show one recipe's ingredients and ordered instructions."""
    recipe = get_recipe(recipe_id)
    if recipe is None:
        abort(404)
    saved_ids = (
        saved_recipe_ids(current_user.id) if current_user.is_authenticated else set()
    )
    if "ingredients" in request.args:
        have = request.args.getlist("ingredients")
    elif current_user.is_authenticated:
        have = list_inventory_items(current_user.id)
    else:
        have = None
    missing_names = set(missing_ingredients(recipe, have)) if have is not None else None
    return render_template(
        "recipe.html",
        recipe=recipe,
        saved_ids=saved_ids,
        missing_names=missing_names,
    )
