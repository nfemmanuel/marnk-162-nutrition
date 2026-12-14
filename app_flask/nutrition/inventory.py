"""HTTP routes for My Kitchen (NUT-43, NUT-59).

The inventory service uses the logged-in user's ID for every lookup and
change. Ingredient suggestions come from a catalogue shared by all users.
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .ingredient_service import group_inventory_items, list_ingredient_names
from .inventory_service import add_inventory_item, list_inventory_items, remove_inventory_item


inventory_blueprint = Blueprint("inventory", __name__)


@inventory_blueprint.route("/inventory")
@login_required
def inventory_list():
    """Show the logged-in user's ingredients grouped by catalogue category."""
    items = list_inventory_items(current_user.id)
    return render_template(
        "inventory.html",
        groups=group_inventory_items(items),
        ingredient_options=list_ingredient_names(),
    )


@inventory_blueprint.route("/inventory", methods=["POST"])
@login_required
def add():
    """Save the submitted ingredients to the logged-in user's kitchen."""
    text = request.form.get("ingredients", "")
    # Split the text area only. The autocomplete field already holds one ingredient.
    names = text.replace("\n", ",").split(",")
    names.append(request.form.get("picked", ""))

    added = 0
    for name in names:
        # The service skips blanks and ingredients the user already has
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
