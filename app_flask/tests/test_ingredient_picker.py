"""Exercise ingredient suggestions and selections through the forms' endpoints."""

import unittest
from html import escape
from unittest.mock import patch

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.ingredient_service import CATEGORIES
from app_flask.nutrition.inventory_service import list_inventory_items
from app_flask.nutrition.models import Food, Ingredient
from app_flask.nutrition.user_service import create_user

from .test_cook import add_recipe


class IngredientPickerTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                # These tests post directly to the forms. CSRF is tested separately.
                "WTF_CSRF_ENABLED": False,
            }
        )
        with self.app.app_context():
            db.create_all()
            for fdc_id, name in enumerate(("chicken", "rice"), start=1):
                db.session.add(
                    Food(fdc_id=fdc_id, description=name, calories=0, protein=0, carbs=0, fat=0)
                )
                category = "Meat & fish" if name == "chicken" else "Grains & pasta"
                db.session.add(Ingredient(name=name, fdc_id=fdc_id, category=category))
            add_recipe("Chicken Rice", ["chicken", "rice"])
        self.client = self.app.test_client()

    def test_my_kitchen_suggests_and_saves_an_ingredient(self):
        with self.app.app_context():
            user_id = create_user("ana@example.com", "secret123").id
        login = self.client.post(
            "/login", data={"email": "ana@example.com", "password": "secret123"}
        )
        self.assertEqual(login.status_code, 302)

        page = self.client.get("/inventory")
        self.assertIn(b'name="picked" list="ingredient-options"', page.data)
        self.assertIn(b'<datalist id="ingredient-options">', page.data)
        self.assertIn(b'<option value="chicken">', page.data)

        response = self.client.post("/inventory", data={"picked": "chicken"}, follow_redirects=True)
        self.assertIn(b"Added 1 ingredient.", response.data)
        with self.app.app_context():
            self.assertEqual(list_inventory_items(user_id), ["chicken"])

    def test_picker_has_all_categories_and_one_checkbox_per_name(self):
        """Filtering reuses the same checkboxes across tabs."""
        html = self.client.get("/cook").get_data(as_text=True)
        for category in ("All",) + CATEGORIES:
            self.assertIn(f'>{escape(category)}</label>', html)
        self.assertIn('data-category="Meat &amp; fish"', html)
        self.assertIn('data-category="Grains &amp; pasta"', html)
        self.assertEqual(html.count('name="picked"'), 2)

    def test_cook_matches_and_keeps_multiple_picks_without_typed_text(self):
        page = self.client.get("/cook")
        self.assertIn(b'name="picked" value="chicken"', page.data)
        self.assertIn(b'name="picked" value="rice"', page.data)

        response = self.client.get(
            "/cook", query_string=[("picked", "chicken"), ("picked", "rice")]
        )
        self.assertIn(b"Chicken Rice", response.data)
        self.assertIn(b"You have everything.", response.data)
        self.assertIn(b'name="picked" value="chicken" checked', response.data)
        self.assertIn(b'name="picked" value="rice" checked', response.data)

    def test_active_category_does_not_limit_recipe_search(self):
        """Both picks count even when the visible tab contains neither one."""
        response = self.client.get("/cook", query_string=[
            ("category", "Fruit"), ("picked", "chicken"), ("picked", "rice")
        ])
        self.assertIn(b"We read: chicken, rice", response.data)
        self.assertIn(b"You have everything.", response.data)
        self.assertIn(b'name="picked" value="chicken" checked', response.data)
        self.assertIn(b'name="picked" value="rice" checked', response.data)

    def test_cook_combines_typed_and_picked_ingredients(self):
        response = self.client.get(
            "/cook", query_string={"ingredients": "rice", "picked": "chicken"}
        )
        self.assertIn(b"Chicken Rice", response.data)
        self.assertIn(b"You have everything.", response.data)
        self.assertIn(b"rice</textarea>", response.data)

    def test_cook_lists_each_recognized_ingredient_once_in_first_seen_order(self):
        response = self.client.get(
            "/cook",
            query_string={"ingredients": "rice, chicken, Rice", "picked": "chicken"},
        )

        self.assertIn(b"<p>We read: rice, chicken</p>", response.data)
        self.assertIn(b"You have everything.", response.data)

    def test_inventory_search_lists_each_saved_ingredient_once(self):
        with self.app.app_context():
            create_user("ana@example.com", "secret123")
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})
        self.client.post(
            "/inventory", data={"ingredients": "rice, Chicken, Rice", "picked": "chicken"}
        )

        response = self.client.get("/cook/inventory")

        self.assertIn(b">chicken, rice</textarea>", response.data)
        self.assertIn(b"Chicken Rice", response.data)

    def test_picks_skip_the_reader(self):
        """Only typed names go through read(); picks are catalogue names already (NUT-60)."""
        with patch("app_flask.nutrition.cook.read", return_value=(["rice"], [])) as reader:
            response = self.client.get(
                "/cook", query_string={"ingredients": "rice", "picked": "chicken"}
            )
        reader.assert_called_once_with(["rice"])
        self.assertIn(b"We read: rice, chicken", response.data)
        self.assertIn(b"You have everything.", response.data)

    def test_cook_ignores_picks_outside_the_catalogue(self):
        with self.app.app_context():
            add_recipe("Toast", ["bread"])

        response = self.client.get("/cook", query_string={"ingredients": "", "picked": "bread"})
        self.assertIn(b"Enter at least one ingredient.", response.data)
        self.assertNotIn(b"Toast", response.data)
