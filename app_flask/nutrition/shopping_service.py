"""Add, list, change, remove and buy the items on a user's to-buy list (NUT-74).

Every function takes the logged-in user's ID and every query filters by it,
so one user's list is never read or changed for another. Amounts use the same
units as My Kitchen, so a bought item can take its amount there.
"""

from decimal import Decimal

from .db import db
from .inventory_service import MAX_QUANTITY
from .matching import clean
from .models import InventoryItem, ShoppingItem, User

# Recipe units that mean the same as one of My Kitchen's units
RECIPE_UNITS = {"g": "g", "kg": "kg", "ml": "ml", "l": "l", "cup": "cups", "cups": "cups"}

# Words after a bare number that still mean whole pieces: "1 chopped" onion is 1 pcs.
# Every word must be one of these, so "5 chopped cloves" of garlic is not 5 pcs.
PIECE_WORDS = {
    "chopped", "sliced", "diced", "minced", "large", "medium", "small", "whole",
    "finely", "thinly", "roughly", "beaten", "halved", "peeled",
}

FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}


def _number(word):
    """Return the number a word means ("2", "0.5", "1/2", "½"), or None."""
    if word in FRACTIONS:
        return FRACTIONS[word]
    top, slash, bottom = word.partition("/")
    try:
        if slash:
            return float(top) / float(bottom)
        return float(word)
    except (ValueError, ZeroDivisionError):
        return None


def amount_from_recipe(text):
    """Turn a recipe amount into (quantity, unit) in My Kitchen's units, or (None, None).

    "100g" -> (100, "g"), "1 1/2 cups" -> (1.5, "cups"), "2" or "1 chopped"
    -> (2, "pcs") and (1, "pcs"). Amounts in other units ("2 tbs", "3 cloves",
    "5 chopped cloves", "Pinch") give no amount, so the list never shows a wrong one.
    """
    words = text.strip().lower().split()
    if not words:
        return None, None
    # Split a number stuck to its unit: "100g" -> "100", "g"
    first = words[0]
    letters_start = len(first)
    while letters_start > 0 and first[letters_start - 1].isalpha():
        letters_start -= 1
    if 0 < letters_start < len(first):
        words = [first[:letters_start], first[letters_start:]] + words[1:]

    quantity = _number(words[0])
    # The same limits as a typed amount; "not (...)" also refuses nan
    if quantity is None or not 0 < quantity <= MAX_QUANTITY:
        return None, None
    rest = words[1:]
    # A fraction after a whole number: "1 1/2", "1 ½"
    if rest and ("/" in rest[0] or rest[0] in FRACTIONS) and _number(rest[0]):
        quantity += _number(rest[0])
        rest = rest[1:]

    if all(word in PIECE_WORDS for word in rest):
        unit = "pcs"
    elif rest[0] in RECIPE_UNITS:
        unit = RECIPE_UNITS[rest[0]]
    else:
        return None, None
    # Keep small quantities intact until after conversion (0.001 kg is 1 g).
    return quantity, unit


# Use the same 240 ml cup as macros.py. Never assume a weight for a volume.
UNIT_SCALES = {
    "g": ("mass", 1), "kg": ("mass", 1000),
    "ml": ("volume", 1), "l": ("volume", 1000), "cups": ("volume", 240),
    "pcs": ("count", 1),
}


def _add_amounts(first, second):
    """Return the total in the first unit, or no amount if a total is unknown."""
    quantity, unit = first
    extra, extra_unit = second
    if quantity is None or extra is None:
        return None, None
    kind, scale = UNIT_SCALES[unit]
    extra_kind, extra_scale = UNIT_SCALES[extra_unit]
    if kind != extra_kind:
        return None, None
    total = Decimal(str(quantity)) + Decimal(str(extra)) * extra_scale / scale
    return float(total), unit


def recipe_amounts(ingredients):
    """Sum repeated lines by name. Leave uncertain totals blank instead of showing a partial amount."""
    amounts = {}
    for item in ingredients:
        name = clean(item.name)
        amount = amount_from_recipe(item.amount)
        if name in amounts:
            total, unit = _add_amounts(amounts[name], amount)
            # Drop floating-point noise from recipe fractions such as ⅓ + ⅔.
            amount = (float(f"{total:.15g}"), unit) if total is not None else (None, None)
        amounts[name] = amount
    return amounts


def add_shopping_items(user_id, names, amounts=None):
    """Put names on the user's list in one transaction. Return how many were new.

    `amounts` can map a name to its (quantity, unit). Blank names and names
    already on the list are skipped, so adding the same recipe twice doesn't
    double anything.
    """
    if db.session.get(User, user_id) is None:
        return 0
    amounts = amounts or {}
    added = set()
    for name in names:
        name = name.strip().lower()
        if not name or name in added or db.session.get(ShoppingItem, (user_id, name)):
            continue
        quantity, unit = amounts.get(name, (None, None))
        db.session.add(ShoppingItem(user_id=user_id, name=name, quantity=quantity, unit=unit))
        added.add(name)
    db.session.commit()
    return len(added)


def list_shopping_items(user_id):
    """Return the names on the user's list from A to Z."""
    query = (
        db.select(ShoppingItem.name)
        .where(ShoppingItem.user_id == user_id)
        .order_by(ShoppingItem.name)
    )
    return db.session.execute(query).scalars().all()


def list_shopping_rows(user_id):
    """Return the user's ShoppingItem rows from A to Z, with their amounts."""
    query = (
        db.select(ShoppingItem)
        .where(ShoppingItem.user_id == user_id)
        .order_by(ShoppingItem.name)
    )
    return db.session.execute(query).scalars().all()


def set_shopping_amount(user_id, name, quantity, unit):
    """Change the amount of one item on the user's list. Return whether it is there.

    The quantity and unit should come from read_amount(); None clears the amount.
    """
    item = db.session.get(ShoppingItem, (user_id, name.strip().lower()))
    if item is None:
        return False
    item.quantity = quantity
    item.unit = unit
    db.session.commit()
    return True


def remove_shopping_item(user_id, name):
    """Take a name off the user's list. Return whether it was there."""
    item = db.session.get(ShoppingItem, (user_id, name.strip().lower()))
    if item is None:
        return False
    db.session.delete(item)
    db.session.commit()
    return True


def buy_shopping_item(user_id, name):
    """Move a name from the user's list into their kitchen. Return whether it was listed.

    Both changes are saved in one transaction. A new kitchen item gets the
    bought amount. Add compatible quantities in the kitchen's unit, keeping
    the existing amount when either quantity is unknown or units conflict.
    """
    name = name.strip().lower()
    item = db.session.get(ShoppingItem, (user_id, name))
    if item is None:
        return False
    kitchen = db.session.get(InventoryItem, (user_id, name))
    if kitchen is None:
        db.session.add(InventoryItem(user_id=user_id, name=name, quantity=item.quantity, unit=item.unit))
    else:
        total, _ = _add_amounts((kitchen.quantity, kitchen.unit), (item.quantity, item.unit))
        if total is not None:
            kitchen.quantity = total
    db.session.delete(item)
    db.session.commit()
    return True
