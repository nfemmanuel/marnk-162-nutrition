"""Find recipes from the ingredients a visitor has (NUT-29, NUT-59).

The search uses GET so both the typed text and the checked choices are in
the URL and survive a reload.
"""

import re
import string

from flask import Blueprint, render_template, request
from flask_login import current_user

from .ingredient_service import list_ingredient_names
from .matching import match_recipes
from .saved_service import saved_recipe_ids


cook_bp = Blueprint("cook", __name__)

# A number or fraction at the start ("2", "1/2", "0.5"), then an optional unit
QUANTITY = re.compile(r"^\d+(?:\s+\d+/\d+|[./]\d+)?\s*(?:(?:kg|g|ml|l|oz|lb|cups?|tbsp|tsp)\b)?\s*", re.IGNORECASE)


def tidy(name):
    """Return a typed name without punctuation at either end or a quantity in front."""
    edge = string.punctuation + string.whitespace
    return QUANTITY.sub("", name.strip(edge), count=1).strip(edge)


@cook_bp.route("/cook")
def cook():
    """Search for recipes using the visitor's typed and selected ingredients."""
    ingredient_options = list_ingredient_names()
    # The checkboxes share a field name, so getlist() reads every checked value.
    picked = set(ingredient_options).intersection(request.args.getlist("picked"))
    results = None
    empty = False
    text = ""
    if "ingredients" in request.args or picked:
        text = request.args.get("ingredients", "")
        have = [tidy(name) for name in re.split(r"[,;\n]", text) if tidy(name)]
        have.extend(picked)
        if have:
            results = match_recipes(have)
        else:
            empty = True

    saved_ids = saved_recipe_ids(current_user.id) if current_user.is_authenticated else set()
    return render_template(
        "cook.html",
        text=text,
        results=results,
        empty=empty,
        saved_ids=saved_ids,
        ingredient_options=ingredient_options,
        picked=picked,
    )
