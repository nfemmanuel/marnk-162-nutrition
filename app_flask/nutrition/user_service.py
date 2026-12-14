"""User validation and persistence operations used by authentication routes.

Keeping these operations here prevents the HTTP layer from depending directly
on SQLAlchemy queries and password-storage details.
"""

import re

from .db import db
from .models import InventoryItem, SavedRecipe, ShoppingItem, User


# This practical application check requires ``name@domain.suffix`` without spaces.
BASIC_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email):
    """Return one canonical form for case-insensitive registration and lookup."""
    return email.strip().lower()


def is_valid_email(email):
    """Return whether an email has the basic shape accepted by this app."""
    return BASIC_EMAIL_PATTERN.fullmatch(normalize_email(email)) is not None


def get_user_by_email(email):
    """Return the user with the normalized email, or ``None`` if none exists."""
    return db.session.execute(
        db.select(User).filter_by(email=normalize_email(email))
    ).scalar_one_or_none()


def get_user_by_id(user_id):
    """Return the user represented by a Flask-Login session ID, if valid."""
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def get_user_by_session_id(session_id):
    """Return the user for an ID made by ``User.get_id()``, or ``None``.

    The ID is "<user id>:<email>". Both parts must still match, so a session
    from a deleted account can't open a new account that got the same ID.
    """
    user_id, _, email = str(session_id).partition(":")
    user = get_user_by_id(user_id)
    if user is None or user.email != email:
        return None
    return user


def delete_user(user_id):
    """Delete a user, their saved recipes, kitchen and to-buy list in one transaction.

    Recipes stay, because other users can have them saved too. Return whether
    the user existed.
    """
    user = db.session.get(User, user_id)
    if user is None:
        return False

    try:
        # Rows that point to the user go first, so no row points to a missing user
        db.session.execute(db.delete(SavedRecipe).where(SavedRecipe.user_id == user_id))
        db.session.execute(db.delete(InventoryItem).where(InventoryItem.user_id == user_id))
        db.session.execute(db.delete(ShoppingItem).where(ShoppingItem.user_id == user_id))
        db.session.delete(user)
        db.session.commit()
    except Exception:
        # Keep everything if any part fails
        db.session.rollback()
        raise
    return True


def create_user(email, password):
    """Normalize the email, hash the password, and persist a new user."""
    new_user = User(email=normalize_email(email))
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()
    return new_user
