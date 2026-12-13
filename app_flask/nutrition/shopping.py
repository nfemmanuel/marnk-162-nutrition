"""HTTP routes for the to-buy list (NUT-74).

The routes only read the form and pick a message. The list itself is kept by
shopping_service, always for the logged-in user.
"""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .inventory_service import UNITS, list_inventory_items, read_amount
from .matching import clean, missing_ingredients
from .models import format_amount
from .recipe_service import get_recipe
from .shopping_service import (
    add_shopping_items,
    amount_from_recipe,
    buy_shopping_item,
    list_shopping_rows,
    remove_shopping_item,
    set_shopping_amount,
)


shopping_blueprint = Blueprint("shopping", __name__)


@shopping_blueprint.route("/to-buy")
@login_required
def to_buy_list():
    """Show the logged-in user's to-buy list from A to Z."""
    return render_template("to_buy.html", items=list_shopping_rows(current_user.id), units=UNITS)


@shopping_blueprint.route("/to-buy/recipe/<int:recipe_id>", methods=["POST"])
@login_required
def add_missing(recipe_id):
    """Add what a recipe needs and the user's kitchen lacks, then go back to the recipe."""
    recipe = get_recipe(recipe_id)
    if recipe is None:
        abort(404)
    # Worked out here from the kitchen, not taken from the form, so the list
    # can only get this recipe's real ingredients
    missing = missing_ingredients(recipe, list_inventory_items(current_user.id))
    # The recipe's own amounts, where they fit My Kitchen's units
    amounts = {clean(item.name): amount_from_recipe(item.amount) for item in recipe.ingredients}
    added = add_shopping_items(current_user.id, missing, amounts)

    if not missing:
        flash("You have everything for this recipe.")
    elif added == 0:
        flash("These are already on your to-buy list.")
    elif added == 1:
        flash("Added 1 ingredient to your to-buy list.")
    else:
        flash(f"Added {added} ingredients to your to-buy list.")
    return redirect(url_for("recipes.detail", recipe_id=recipe_id))


@shopping_blueprint.route("/to-buy/remove", methods=["POST"])
@login_required
def remove():
    """Take one item off the logged-in user's list."""
    name = request.form.get("name", "")
    if remove_shopping_item(current_user.id, name):
        flash(f"Removed {name}.")
    return redirect(url_for("shopping.to_buy_list"))


@shopping_blueprint.route("/to-buy/bought", methods=["POST"])
@login_required
def bought():
    """Move one bought item from the logged-in user's list into My Kitchen."""
    name = request.form.get("name", "")
    if buy_shopping_item(current_user.id, name):
        flash(f"{name} is in your kitchen now.")
    return redirect(url_for("shopping.to_buy_list"))


@shopping_blueprint.route("/to-buy/amount", methods=["POST"])
@login_required
def change_amount():
    """Change or clear the amount of one item on the logged-in user's list."""
    name = request.form.get("name", "")
    quantity, unit, error = read_amount(
        request.form.get("quantity", ""), request.form.get("unit", "")
    )
    if error:
        flash(error)
    elif not set_shopping_amount(current_user.id, name, quantity, unit):
        flash(f"{name} is not on your to-buy list.")
    elif quantity is None:
        flash(f"Cleared the amount of {name}.")
    else:
        flash(f"{name}: {format_amount(quantity, unit)}.")
    return redirect(url_for("shopping.to_buy_list"))
