"""Public recipe detail pages."""

from flask import Blueprint, abort, render_template, request
from flask_login import current_user

from .ingredient_service import ingredient_emojis
from .inventory_service import kitchen_names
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
    missing = None
    missing_names = None
    saved_ids = set()
    if current_user.is_authenticated:
        kitchen = kitchen_names(current_user.id)
        missing = missing_ingredients(recipe, kitchen)
        if kitchen:
            missing_names = missing
        saved_ids = saved_recipe_ids(current_user.id)
    # Search controls the marks. The to-buy action always uses the saved kitchen.
    searched = [name for name in request.args.getlist("ingredients") if name.strip()]
    if searched:
        missing_names = missing_ingredients(recipe, searched)
    return render_template(
        "recipe.html",
        recipe=recipe,
        missing=missing,
        missing_names=missing_names,
        saved_ids=saved_ids,
        emojis=ingredient_emojis(ingredient.name for ingredient in recipe.ingredients),
    )
