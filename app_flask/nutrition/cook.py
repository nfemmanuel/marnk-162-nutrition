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
from .reading import read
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
    have, unknown = [], []
    if "ingredients" in request.args or picked:
        text = request.args.get("ingredients", "")
        typed = [tidy(name) for name in re.split(r"[,;\n]", text) if tidy(name)]
        if typed or picked:
            # Only the typed names we could read are matched (NUT-60)
            if typed:
                have, unknown = read(typed)
            # Picks are already catalogue names, so they skip read()
            have.extend(sorted(picked))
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
        have=have,
        unknown=unknown,
        ingredient_options=ingredient_options,
        picked=picked,
    )
