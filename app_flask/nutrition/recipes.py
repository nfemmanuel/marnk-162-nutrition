"""Public recipe detail pages."""

from flask import Blueprint, abort, render_template
from flask_login import current_user

from .inventory_service import list_inventory_items
from .matching import missing_ingredients
from .recipe_service import get_recipe


recipes_bp = Blueprint("recipes", __name__)


@recipes_bp.route("/recipes/<int:recipe_id>")
def detail(recipe_id):
    """Show one recipe's ingredients and ordered instructions."""
    recipe = get_recipe(recipe_id)
    if recipe is None:
        abort(404)
    # What a signed-in user still needs, for the to-buy button (NUT-74)
    missing = (
        missing_ingredients(recipe, list_inventory_items(current_user.id))
        if current_user.is_authenticated else []
    )
    return render_template("recipe.html", recipe=recipe, missing=missing)
