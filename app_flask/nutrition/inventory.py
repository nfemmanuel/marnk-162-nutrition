"""HTTP routes for a user's kitchen inventory, the My Kitchen page (NUT-43).

The routes only handle the request and the response. Database work stays in
``inventory_service``, and every call passes the logged-in user's ID, so a
user can only see and change their own kitchen.
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .inventory_service import add_inventory_item, list_inventory_items, remove_inventory_item


inventory_blueprint = Blueprint("inventory", __name__)


@inventory_blueprint.route("/inventory")
@login_required
def inventory_list():
    """Show the logged-in user's ingredients from A to Z, with a form to add more."""
    items = list_inventory_items(current_user.id)
    return render_template("inventory.html", items=items)


@inventory_blueprint.route("/inventory", methods=["POST"])
@login_required
def add():
    """Add every ingredient typed in the box, then show the page again."""
    text = request.form.get("ingredients", "")
    # Commas and new lines both separate ingredients
    names = text.replace("\n", ",").split(",")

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
