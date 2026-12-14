"""Persist the ingredient lists used by My Kitchen and recipe matching.

The caller supplies the authenticated user's ID so each operation can be
scoped to that account. Amounts are optional (NUT-73) and matching never
looks at them.
"""

from sqlalchemy.exc import IntegrityError

from .db import db
from .models import InventoryItem, User
from .reading import read_keeping_catalogue

UNITS = ("pcs", "g", "kg", "ml", "l", "cups")
MAX_QUANTITY = 100000


def read_amount(quantity_text, unit):
    """Check a typed amount and return (quantity, unit, error).

    A blank quantity means "no amount" and gives (None, None, None). A good
    amount gives a number and a unit with no error. Anything else gives an
    error message for the user and no amount.
    """
    quantity_text = quantity_text.strip().replace(",", ".")
    if not quantity_text:
        return None, None, None
    try:
        quantity = float(quantity_text)
    except ValueError:
        return None, None, f'"{quantity_text}" is not a number.'
    # "not (... )" also refuses nan, which fails every comparison
    if not 0 < quantity <= MAX_QUANTITY:
        return None, None, f"The amount must be more than 0 and at most {MAX_QUANTITY}."
    unit = unit.strip().lower()
    if unit not in UNITS:
        return None, None, "Pick a unit from the list: " + ", ".join(UNITS) + "."
    return quantity, unit, None


def add_inventory_item(user_id, name, quantity=None, unit=None):
    """Return False for blanks, duplicates, or unknown users, and True for an insert.

    The quantity and unit should come from read_amount(), or both be None.
    """
    name = name.strip().lower()
    if not name or db.session.get(User, user_id) is None:
        return False
    if db.session.get(InventoryItem, (user_id, name)) is not None:
        return False

    db.session.add(InventoryItem(user_id=user_id, name=name, quantity=quantity, unit=unit))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # Another request may have inserted this same item first.
        if db.session.get(InventoryItem, (user_id, name)) is None:
            raise
        return False
    return True


def list_inventory_items(user_id):
    """Return an alphabetical list of name strings for display or matching."""
    query = (
        db.select(InventoryItem.name)
        .where(InventoryItem.user_id == user_id)
        .order_by(InventoryItem.name)
    )
    return db.session.execute(query).scalars().all()


def kitchen_names(user_id):
    """Return the user's kitchen as names we can match, read the same way everywhere (NUT-64).

    Search, the recipe page and the to-buy list all use this, so a name stored
    before reading existed ("chiken") counts as chicken in all three.
    """
    return read_keeping_catalogue(list_inventory_items(user_id))[0]


def list_inventory_rows(user_id):
    """Return the user's InventoryItem rows from A to Z, with their amounts."""
    query = (
        db.select(InventoryItem)
        .where(InventoryItem.user_id == user_id)
        .order_by(InventoryItem.name)
    )
    return db.session.execute(query).scalars().all()


def set_inventory_amount(user_id, name, quantity, unit):
    """Change the amount of one of the user's items. Return whether the item exists.

    The quantity and unit should come from read_amount(); None clears the amount.
    """
    item = db.session.get(InventoryItem, (user_id, name.strip().lower()))
    if item is None:
        return False
    item.quantity = quantity
    item.unit = unit
    db.session.commit()
    return True


def remove_inventory_item(user_id, name):
    """Return whether the user had a matching name to remove."""
    name = name.strip().lower()
    if not name:
        return False
    item = db.session.get(InventoryItem, (user_id, name))
    if item is None:
        return False

    db.session.delete(item)
    db.session.commit()
    return True
