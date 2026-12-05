"""The "what can I cook" page (NUT-29).

The user types the ingredients they have and sees the recipes they can make,
using match_recipes() from matching.py. The form is a GET, so the ingredients
are in the page address and a reload shows the same results.
"""

import re
import string

from flask import Blueprint, render_template, request
from flask_login import current_user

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
    """Show the form, and when ingredients are in the address the recipes that fit the ingredients."""
    results = None
    empty = False
    text = ""
    have, unknown = [], []
    if "ingredients" in request.args:
        text = request.args.get("ingredients", "")
        typed = [tidy(name) for name in re.split(r"[,;\n]", text) if tidy(name)]
        if typed:
            # Only the names we could read are matched (NUT-60)
            have, unknown = read(typed)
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
    )
