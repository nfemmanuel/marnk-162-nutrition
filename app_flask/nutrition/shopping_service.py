"""Add, list, remove and buy the items on a user's to-buy list (NUT-74).

Every function takes the logged-in user's ID and every query filters by it,
so one user's list is never read or changed for another.
"""

from .db import db
from .models import InventoryItem, ShoppingItem, User


def add_shopping_items(user_id, names):
    """Put names on the user's list in one transaction. Return how many were new.

    Blank names and names already on the list are skipped.
    """
    if db.session.get(User, user_id) is None:
        return 0
    added = set()
    for name in names:
        name = name.strip().lower()
        if not name or name in added or db.session.get(ShoppingItem, (user_id, name)):
            continue
        db.session.add(ShoppingItem(user_id=user_id, name=name))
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

    Both changes are saved in one transaction. If the kitchen already has the
    name, it is only taken off the list.
    """
    name = name.strip().lower()
    item = db.session.get(ShoppingItem, (user_id, name))
    if item is None:
        return False
    db.session.delete(item)
    if db.session.get(InventoryItem, (user_id, name)) is None:
        db.session.add(InventoryItem(user_id=user_id, name=name))
    db.session.commit()
    return True
