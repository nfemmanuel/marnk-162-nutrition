"""Database tables for the app, written as SQLAlchemy models.

Passwords are never stored: set_password() saves a salted werkzeug hash, and
check_password() compares a password against it.
"""

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .db import db


def format_amount(quantity, unit):
    """Return an amount as text, like "6 pcs" or "0.5 kg", or "" when there is none."""
    if quantity is None:
        return ""
    if unit == "cups" and quantity == 1:
        unit = "cup"
    # %g drops a useless ".0", so 6.0 shows as "6"
    return f"{quantity:g} {unit}"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        """Return the ID Flask-Login keeps in the session: "<id>:<email>".

        SQLite can give a deleted user's ID to the next new user, so the
        email is kept too and checked when the session is loaded (NUT-57).
        """
        return f"{self.id}:{self.email}"


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    source = db.Column(db.String(40), nullable=False)
    source_id = db.Column(db.String(40), nullable=False)
    source_url = db.Column(db.String(255), nullable=False)
    image_url = db.Column(db.String(500))
    source_link = db.Column(db.String(500))
    __table_args__ = (db.UniqueConstraint("source", "source_id"),)
    ingredients = db.relationship(
        "RecipeIngredient", backref="recipe", cascade="all, delete-orphan"
    )
    steps = db.relationship(
        "RecipeStep",
        backref="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeStep.step_number",
    )


class RecipeIngredient(db.Model):
    __tablename__ = "recipe_ingredients"

    id = db.Column(db.Integer, primary_key=True)
    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.String(100), nullable=False)


class RecipeStep(db.Model):
    """An ordered instruction belonging to a recipe."""

    __tablename__ = "recipe_steps"

    id = db.Column(db.Integer, primary_key=True)
    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), nullable=False)
    step_number = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    __table_args__ = (db.UniqueConstraint("recipe_id", "step_number"),)


class Food(db.Model):
    """A food from USDA FoodData Central, with its calories and macros per 100 g.

    fdc_id is USDA's own ID, so every row can be checked on fdc.nal.usda.gov.
    """

    __tablename__ = "foods"

    fdc_id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(200), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    protein = db.Column(db.Float, nullable=False)
    carbs = db.Column(db.Float, nullable=False)
    fat = db.Column(db.Float, nullable=False)


class Ingredient(db.Model):
    """An ingredient name used in recipes (lowercase) and the USDA food it means.

    Several names can share one food ("onion", "onions"), so the numbers are
    stored once, in foods. Spices have no food: they add almost nothing, so
    recipe totals skip them.
    """

    __tablename__ = "ingredients"

    name = db.Column(db.String(120), primary_key=True)
    fdc_id = db.Column(db.Integer, db.ForeignKey("foods.fdc_id"))
    category = db.Column(db.String(32))
    emoji = db.Column(db.String(8))


class SavedRecipe(db.Model):
    """A recipe a user saved so they can find it again.

    One row links one user to one recipe. The pair is the primary key, so the
    database itself refuses to save the same recipe twice for one user.
    """

    __tablename__ = "saved_recipes"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), primary_key=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class InventoryItem(db.Model):
    """A free-form ingredient in a user's kitchen inventory.

    The two-column key lets different users save the same ingredient
    while keeping each user's list unique. The amount is optional (NUT-73):
    "6 pcs" is quantity 6 and unit "pcs", and an item with no amount has
    both left empty.
    """

    __tablename__ = "inventory_items"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    name = db.Column(db.String(120), primary_key=True)
    quantity = db.Column(db.Float)
    unit = db.Column(db.String(10))

    def amount(self):
        """Return the amount as text, like "6 pcs", or "" when there is none."""
        return format_amount(self.quantity, self.unit)


class ShoppingItem(db.Model):
    """An ingredient on a user's to-buy list (NUT-74).

    Like saved_recipes, the pair (user, name) is the primary key, so the
    database itself keeps one copy of each name per user. The amount is
    optional and works like the one in My Kitchen.
    """

    __tablename__ = "shopping_items"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    name = db.Column(db.String(120), primary_key=True)
    quantity = db.Column(db.Float)
    unit = db.Column(db.String(10))
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def amount(self):
        """Return the amount as text, like "1.2 kg", or "" when there is none."""
        return format_amount(self.quantity, self.unit)
