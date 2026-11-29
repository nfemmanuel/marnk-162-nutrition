"""Persist the ingredient lists used by My Kitchen and recipe matching.

The caller supplies the authenticated user's ID so each operation can be
scoped to that account.
"""

from sqlalchemy.exc import IntegrityError

from .db import db
from .models import InventoryItem, User


def add_inventory_item(user_id, name):
    """Return False for blanks, duplicates, or unknown users, and True for an insert."""
    name = name.strip().lower()
    if not name or db.session.get(User, user_id) is None:
        return False
    if db.session.get(InventoryItem, (user_id, name)) is not None:
        return False

    db.session.add(InventoryItem(user_id=user_id, name=name))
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
