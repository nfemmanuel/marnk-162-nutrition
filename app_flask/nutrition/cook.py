"""Find recipes from typed ingredients, checked choices, or the logged-in user's kitchen."""

import re
import string

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from .inventory_service import list_inventory_items
from .ingredient_service import CATEGORIES, ingredient_categories, ingredient_emojis
from .matching import match_recipes
from .reading import read, read_keeping_catalogue
from .saved_service import saved_recipe_ids

cook_bp = Blueprint("cook", __name__)

# A number or fraction at the start ("2", "1/2", "0.5"), then an optional unit
QUANTITY = re.compile(
    r"^\d+(?:\s+\d+/\d+|[./]\d+)?\s*(?:(?:kg|g|ml|l|oz|lb|cups?|tbsp|tsp)\b)?\s*",
    re.IGNORECASE,
)


def tidy(name):
    """Return a typed name without punctuation at either end or a quantity in front."""
    edge = string.punctuation + string.whitespace
    return QUANTITY.sub("", name.strip(edge), count=1).strip(edge)


def render_cook_page(
    ingredient_options,
    *,
    picked=(),
    text="",
    results=None,
    empty_message=None,
    from_inventory=False,
    have=(),
    unknown=()
):
    """Render the search form and results with the current user's saved recipes."""
    saved_ids = (
        saved_recipe_ids(current_user.id) if current_user.is_authenticated else set()
    )
    return render_template(
        "cook.html",
        text=text,
        results=results,
        empty_message=empty_message,
        saved_ids=saved_ids,
        from_inventory=from_inventory,
        ingredient_options=ingredient_options,
        emojis=ingredient_emojis(have),
        categories=CATEGORIES,
        picked=picked,
        have=have,
        unknown=unknown,
    )


@cook_bp.route("/cook")
def cook():
    """Search for recipes using the visitor's typed and selected ingredients."""
    ingredient_options = ingredient_categories()
    picked = set(ingredient_options).intersection(request.args.getlist("picked"))
    text = request.args.get("ingredients", "")
    results = None
    empty_message = None
    have, unknown = [], []

    if "ingredients" in request.args or picked:
        typed = [tidy(name) for name in re.split(r"[,;\n]", text) if tidy(name)]
        if typed or picked:
            # Only typed names need to be read. Picks are already catalogue names.
            if typed:
                have, unknown = read(typed)
            have.extend(sorted(picked))
            # A typed ingredient can also be selected in the picker.
            have = list(dict.fromkeys(have))
            results = match_recipes(have)
        else:
            empty_message = "Enter at least one ingredient."

    return render_cook_page(
        ingredient_options,
        picked=picked,
        text=text,
        results=results,
        empty_message=empty_message,
        have=have,
        unknown=unknown,
    )


@cook_bp.route("/cook/inventory")
@login_required
def cook_from_inventory():
    """Find matches using the ingredients saved by the logged-in user."""
    stored = list_inventory_items(current_user.id)
    # NUT-64: match with the names we can read and report items we can't
    have, unknown = read_keeping_catalogue(stored)
    return render_cook_page(
        ingredient_categories(),
        text=", ".join(stored),
        results=match_recipes(have) if stored else None,
        from_inventory=True,
        have=have,
        unknown=unknown,
    )
