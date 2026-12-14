"""HTTP routes for My Kitchen (NUT-43, NUT-59, NUT-64, NUT-73).

The inventory service uses the logged-in user's ID for every lookup and
change. Ingredient suggestions come from a catalogue shared by all users.
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .ingredient_service import group_inventory_items, ingredient_categories, ingredient_emojis
from .inventory_service import (
    UNITS,
    add_inventory_item,
    list_inventory_rows,
    read_amount,
    remove_inventory_item,
    set_inventory_amount,
)
from .models import format_amount
from .reading import read_keeping_catalogue


inventory_blueprint = Blueprint("inventory", __name__)


@inventory_blueprint.route("/inventory")
@login_required
def inventory_list():
    """Show the logged-in user's ingredients in picker order."""
    items = list_inventory_rows(current_user.id)
    categories = ingredient_categories()
    return render_template(
        "inventory.html",
        groups=group_inventory_items(items, categories),
        units=UNITS,
        ingredient_options=categories.keys(),
        emojis=ingredient_emojis(item.name for item in items),
    )


@inventory_blueprint.route("/inventory", methods=["POST"])
@login_required
def add():
    """Save the submitted ingredients to the logged-in user's kitchen."""
    text = request.form.get("ingredients", "")
    # Split the text area only. The autocomplete field already holds one ingredient.
    names = text.replace("\n", ",").split(",")
    names.append(request.form.get("picked", ""))
    names = [name for name in names if name.strip()]

    quantity, unit, error = read_amount(
        request.form.get("quantity", ""), request.form.get("unit", "")
    )
    if error is None and quantity is not None and len(names) != 1:
        error = "Add an amount to one ingredient at a time."
    if error:
        flash(error)
        return redirect(url_for("inventory.inventory_list"))

    # NUT-64: keep the names we can read (as our names, exact catalogue names as they are)
    # and report the rest once each
    names, unknown = read_keeping_catalogue([name.strip() for name in names])
    unknown = list(dict.fromkeys(unknown))
    if unknown:
        flash("We couldn't read: " + ", ".join(unknown) + ". Try another name for it.")
    if unknown and not names:
        return redirect(url_for("inventory.inventory_list"))

    if quantity is not None:
        # One ingredient with an amount: add it, or update the amount if I have it
        name = names[0].strip().lower()
        if not add_inventory_item(current_user.id, name, quantity, unit):
            set_inventory_amount(current_user.id, name, quantity, unit)
        flash(f"{name}: {format_amount(quantity, unit)}.")
        return redirect(url_for("inventory.inventory_list"))

    added = 0
    for name in names:
        # The service skips ingredients the user already has
        if add_inventory_item(current_user.id, name):
            added += 1

    if added == 0:
        flash("Nothing new to add.")
    elif added == 1:
        flash("Added 1 ingredient.")
    else:
        flash(f"Added {added} ingredients.")
    return redirect(url_for("inventory.inventory_list"))


@inventory_blueprint.route("/inventory/remove", methods=["POST"])
@login_required
def remove():
    """Take one ingredient out of the logged-in user's kitchen and show the page again."""
    name = request.form.get("name", "")
    if remove_inventory_item(current_user.id, name):
        flash(f"Removed {name}.")
    return redirect(url_for("inventory.inventory_list"))


@inventory_blueprint.route("/inventory/amount", methods=["POST"])
@login_required
def change_amount():
    """Change or clear the amount of one ingredient in the logged-in user's kitchen."""
    name = request.form.get("name", "")
    quantity, unit, error = read_amount(
        request.form.get("quantity", ""), request.form.get("unit", "")
    )
    if error:
        flash(error)
    elif not set_inventory_amount(current_user.id, name, quantity, unit):
        flash(f"{name} is not in your kitchen.")
    elif quantity is None:
        flash(f"Cleared the amount of {name}.")
    else:
        flash(f"{name}: {format_amount(quantity, unit)}.")
    return redirect(url_for("inventory.inventory_list"))
