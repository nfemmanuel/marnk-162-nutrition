"""Check how catalogue emojis are chosen and where they appear."""

import unittest
from unicodedata import lookup

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.ingredient_emoji import choose_emoji
from app_flask.nutrition.inventory_service import add_inventory_item
from app_flask.nutrition.models import Food, Ingredient, Recipe, RecipeIngredient
from app_flask.nutrition.user_service import create_user


class ChooseEmojiTest(unittest.TestCase):
    def test_searches_whole_names_and_word_variants(self):
        for name, category, unicode_name in (
            ("tomato", "Vegetables", "TOMATO"),
            ("grape", "Fruit", "GRAPES"),
            ("cherry tomatoes", "Vegetables", "TOMATO"),
            ("garlic clove", "Vegetables", "GARLIC"),
            ("bell pepper", "Vegetables", "BELL PEPPER"),
        ):
            with self.subTest(name=name):
                self.assertEqual(choose_emoji(name, category), lookup(unicode_name))

    def test_filters_unrelated_glyphs_and_handles_known_false_matches(self):
        for name, category, unicode_name in (
            ("chicken legs", "Meat & fish", "CHICKEN"),
            ("chicken wings", "Meat & fish", "CHICKEN"),
            ("chicken wing", "Meat & fish", "CHICKEN"),
            ("egg plants", "Vegetables", "AUBERGINE"),
            ("cooking wine", "Pantry & baking", "WINE GLASS"),
            ("peanut butter", "Pantry & baking", "PEANUTS"),
        ):
            with self.subTest(name=name):
                self.assertEqual(choose_emoji(name, category), lookup(unicode_name))

    def test_falls_back_to_the_category_or_returns_none(self):
        self.assertEqual(choose_emoji("farfalle", "Grains & pasta"), lookup("EAR OF RICE"))
        self.assertIsNone(choose_emoji("unlisted ingredient", None))


class IngredientEmojiPageTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "WTF_CSRF_ENABLED": False,
        })
        self.client = self.app.test_client()
        self.icon = f'<span aria-hidden="true">{lookup("TOMATO")}</span>'
        self.carrot_icon = f'<span aria-hidden="true">{lookup("CARROT")}</span>'
        with self.app.app_context():
            self.addCleanup(db.engine.dispose)
            db.create_all()
            db.session.add(Food(
                fdc_id=1, description="Tomato", calories=0, protein=0, carbs=0, fat=0
            ))
            db.session.add(Ingredient(
                name="tomato", fdc_id=1, category="Vegetables", emoji=lookup("TOMATO")
            ))
            db.session.add(Ingredient(
                name="carrots", category="Vegetables", emoji=lookup("CARROT")
            ))
            recipe = Recipe(
                name="Tomato salad", source="test", source_id="salad", source_url=""
            )
            recipe.ingredients.extend([
                RecipeIngredient(name="Tomato", amount="1"),
                RecipeIngredient(name="Carrot", amount="2"),
                RecipeIngredient(name="Unlisted ingredient", amount="2 tsp"),
            ])
            db.session.add(recipe)
            db.session.commit()
            self.recipe_id = recipe.id

    def test_picker_and_reading_show_the_icon_but_keep_plain_values(self):
        html = self.client.get("/cook", query_string={"picked": "tomato"}).get_data(as_text=True)

        self.assertRegex(
            html,
            r'<label data-category="Vegetables">\s*'
            r'<input type="checkbox" name="picked" value="tomato" checked>\s*'
            rf'{self.icon} tomato\s*</label>',
        )
        self.assertIn(f"<p>We read: {self.icon} tomato</p>", html)
        self.assertIn("Tomato salad", html)

    def test_search_reuses_stored_icons_for_singular_and_plural_names(self):
        html = self.client.get(
            "/cook", query_string={"ingredients": "carrot, tomatoes"},
        ).get_data(as_text=True)

        self.assertIn(
            f"<p>We read: {self.carrot_icon} carrot, {self.icon} tomatoes</p>", html
        )

    def test_kitchen_shows_icons_for_catalogue_names_and_their_variants(self):
        with self.app.app_context():
            user = create_user("ana@example.com", "secret123")
            add_inventory_item(user.id, "tomato")
            add_inventory_item(user.id, "carrot")
            add_inventory_item(user.id, "unlisted ingredient")
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})

        kitchen = self.client.get("/inventory").get_data(as_text=True)
        results = self.client.get("/cook/inventory").get_data(as_text=True)

        self.assertIn('<option value="tomato">', kitchen)
        self.assertIn(f"{self.carrot_icon} carrot", kitchen)
        self.assertIn(f"{self.icon} tomato", kitchen)
        self.assertEqual(kitchen.count(self.icon), 1)
        self.assertRegex(kitchen, r'class="item-name">\s*unlisted ingredient\s*</span>')
        self.assertIn(f"We read: {self.carrot_icon} carrot, {self.icon} tomato", results)
        self.assertIn(", unlisted ingredient</p>", results)

    def test_recipe_preserves_amounts_and_names_with_or_without_an_icon(self):
        html = self.client.get(f"/recipes/{self.recipe_id}").get_data(as_text=True)

        self.assertIn(f"<li>1 {self.icon} Tomato</li>", html)
        self.assertIn(f"<li>2 {self.carrot_icon} Carrot</li>", html)
        self.assertIn("<li>2 tsp Unlisted ingredient</li>", html)
