"""Public recipe detail pages."""

from flask import Blueprint, abort, render_template

from .recipe_service import get_recipe


recipes_bp = Blueprint("recipes", __name__)


@recipes_bp.route("/recipes/<int:recipe_id>")
def detail(recipe_id):
    """Show one recipe's ingredients and ordered instructions."""
    recipe = get_recipe(recipe_id)
    if recipe is None:
        abort(404)
    return render_template("recipe.html", recipe=recipe)
