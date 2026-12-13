"""Tests for manual and My Kitchen recipe searches (NUT-29, NUT-44).

Each test uses an in-memory database and Flask's test client, so it goes
through the real route.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item
from app_flask.nutrition.models import Food, Ingredient, Recipe, RecipeIngredient
from app_flask.nutrition.user_service import create_user


def add_recipe(name, ingredients):
    """Store a recipe with these ingredient names."""
    recipe = Recipe(name=name, source="test", source_id=name, source_url="")
    for ingredient in ingredients:
        recipe.ingredients.append(RecipeIngredient(name=ingredient, amount="1"))
    db.session.add(recipe)
    db.session.commit()


class CookPageTest(unittest.TestCase):
    """The /cook page with a small set of recipes."""

    def setUp(self):
        """Make a test app with an in-memory database and two recipes."""
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
            }
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        add_recipe("Omelette", ["Eggs", "Butter"])
        add_recipe("Pancakes", ["Eggs", "Milk", "Flour"])
        self.client = self.app.test_client()

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def search(self, text):
        """Search with this text in the page address and return the page as text."""
        response = self.client.get("/cook", query_string={"ingredients": text})
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def log_in(self, email):
        """Start a session for an existing test user."""
        self.client.post("/login", data={"email": email, "password": "secret123"})

    def test_get_shows_form(self):
        """The page loads with a form and no results."""
        response = self.client.get("/cook")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("<form", page)
        self.assertIn('name="ingredients"', page)
        self.assertIn('method="get"', page)
        self.assertNotIn("Omelette", page)

    def test_results_best_first_with_missing(self):
        """Recipes come back with the fewest missing first, and name what is missing."""
        page = self.search("eggs, butter")
        self.assertIn("Omelette", page)
        self.assertIn("Pancakes", page)
        self.assertLess(page.index("Omelette"), page.index("Pancakes"))
        self.assertIn("milk", page)
        self.assertIn("flour", page)

    def test_ordinary_list_shows_a_partial_match_and_missing_ingredients(self):
        """A short fridge list shows a closest recipe even when several things are missing."""
        add_recipe(
            "Chicken Curry",
            ["Chicken Breast", "Eggplant", "Curry Paste", "Coconut Milk"],
        )
        for fdc_id, name in ((1, "chicken"), (2, "onion"), (3, "rice")):
            db.session.add(
                Food(fdc_id=fdc_id, description=name, calories=0, protein=0, carbs=0, fat=0)
            )
            db.session.add(Ingredient(name=name, fdc_id=fdc_id))
        db.session.commit()

        page = self.search("chicken, onion, rice")
        self.assertIn("Chicken Curry", page)
        self.assertIn("Still needed: coconut milk, curry paste, eggplant", page)

    def test_search_keeps_typed_text(self):
        """The typed ingredients stay in the box after a search."""
        page = self.search("eggs, butter")
        self.assertIn("eggs, butter</textarea>", page)
        self.assertNotIn("Using ingredients from My Kitchen", page)

    def test_post_not_allowed(self):
        """Searching is a GET only, so a POST is refused."""
        response = self.client.post("/cook", data={"ingredients": "eggs"})
        self.assertEqual(response.status_code, 405)

    def test_newline_separated(self):
        """Ingredients can be separated by new lines."""
        page = self.search("eggs\nbutter")
        self.assertIn("Omelette", page)

    def test_quantity_in_front_is_ignored(self):
        """ "2 eggs, butter" finds the recipe that uses eggs and butter."""
        page = self.search("2 eggs, butter")
        self.assertLess(page.index("Omelette"), page.index("Pancakes"))
        self.assertIn("You have everything.", page)

    def test_quantity_and_trailing_punctuation_are_ignored(self):
        """"2 eggs." is read as eggs."""
        page = self.search("2 eggs.")
        self.assertIn("Omelette", page)
        self.assertIn("Still needed: butter", page)

    def test_trailing_punctuation_is_ignored(self):
        """ "eggs." matches eggs."""
        page = self.search("eggs.")
        self.assertIn("Omelette", page)
        self.assertIn("Still needed: butter", page)

    def test_semicolon_separated(self):
        """A semicolon splits ingredients like a comma."""
        page = self.search("eggs; butter")
        self.assertIn("Omelette", page)
        self.assertIn("You have everything.", page)

    def test_fraction_and_unit_are_ignored(self):
        """ "1/2 cup flour" and "1 1/2 cups flour" are just flour."""
        for typed in ("1/2 cup flour", "1 1/2 cups flour"):
            self.assertIn("Pancakes", self.search(typed), typed)

    def test_metric_unit_is_ignored(self):
        """ "200g chicken" and "200G chicken" are just chicken."""
        add_recipe("Chicken Rice", ["Chicken", "Rice"])
        for typed in ("200g chicken", "200G chicken"):
            self.assertIn("Chicken Rice", self.search(typed), typed)

    def test_tidy_leaves_plain_name_alone(self):
        """A name with no quantity or punctuation is unchanged."""
        from app_flask.nutrition.cook import tidy

        self.assertEqual(tidy("olive oil"), "olive oil")
        self.assertEqual(tidy("2 gold potatoes"), "gold potatoes")
        self.assertEqual(tidy("1/2 cup flour"), "flour")
        self.assertEqual(tidy("200g chicken"), "chicken")
        self.assertEqual(tidy("eggs."), "eggs")

    def test_empty_submission(self):
        """An empty submission asks for an ingredient and shows no results."""
        page = self.search("  , \n ")
        self.assertIn("Enter at least one ingredient", page)
        self.assertNotIn("Omelette", page)

    def test_no_matches(self):
        """Ingredients no recipe uses give a friendly message."""
        page = self.search("dragon fruit")
        self.assertIn("No recipes yet", page)

    # NUT-67: result headings in the nut. brand voice
    def test_results_heading(self):
        """Matches are introduced with the brand heading."""
        page = self.search("eggs, butter")
        self.assertIn("Look what you can make.", page)
        self.assertNotIn("a few ingredients short", page)

    def test_no_results_heading(self):
        """No matches get the friendly brand heading instead."""
        page = self.search("dragon fruit")
        self.assertIn("We're a few ingredients short.", page)
        self.assertNotIn("Look what you can make.", page)

    def test_logged_out_can_search_without_save_button(self):
        """A visitor who is not logged in gets results but no Save button."""
        page = self.search("eggs")
        self.assertIn("Omelette", page)
        self.assertNotIn(">Save<", page)

    def test_logged_in_sees_save_button(self):
        """A logged-in user gets a Save button on each result."""
        create_user("ana@example.com", "secret123")
        self.log_in("ana@example.com")
        page = self.search("eggs, butter")
        self.assertEqual(page.count(">Save<"), 2)

    def test_inventory_search_requires_login(self):
        """A guest must log in to search from a saved kitchen."""
        response = self.client.get("/cook/inventory")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.startswith("/login?"))

    def test_inventory_search_uses_only_the_logged_in_users_ingredients(self):
        """Switching accounts changes the matches to the new user's ingredients."""
        ana = create_user("ana@example.com", "secret123")
        ben = create_user("ben@example.com", "secret123")
        add_inventory_item(ana.id, "butter")
        add_inventory_item(ben.id, "flour")
        add_inventory_item(ben.id, "milk")

        self.log_in(ana.email)
        response = self.client.get(
            "/cook/inventory", query_string={"ingredients": "flour"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Omelette", response.data)
        self.assertNotIn(b"Pancakes", response.data)
        self.assertIn(b"butter</textarea>", response.data)
        self.assertIn(b"Using ingredients from My Kitchen", response.data)
        self.assertIn(b'action="/cook"', response.data)
        self.assertIn(b">Save<", response.data)

        self.client.post("/logout")
        self.log_in(ben.email)
        response = self.client.get("/cook/inventory")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Pancakes", response.data)
        self.assertNotIn(b"Omelette", response.data)
        self.assertIn(b"Still needed: eggs</p>", response.data)

    def test_empty_kitchen_message_when_another_user_has_ingredients(self):
        """An empty kitchen points back to My Kitchen even when another user has food."""
        create_user("ana@example.com", "secret123")
        ben = create_user("ben@example.com", "secret123")
        add_inventory_item(ben.id, "eggs")

        self.log_in("ana@example.com")
        response = self.client.get("/cook/inventory")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Nothing to cook with?", response.data)
        self.assertIn(
            b'Add an ingredient in <a href="/inventory">My Kitchen</a>', response.data
        )
        self.assertNotIn(b"Omelette", response.data)
        self.assertNotIn(b"Pancakes", response.data)

    def test_kitchen_with_only_salt_has_no_matches(self):
        """A kitchen with only a staple gets the no-matches message."""
        ana = create_user("ana@example.com", "secret123")
        add_inventory_item(ana.id, "salt")
        self.log_in(ana.email)

        page = self.client.get("/cook/inventory")

        self.assertIn(b"No recipes yet", page.data)
        self.assertNotIn(b"Nothing to cook with?", page.data)

    # NUT-60: read what the user typed as one of our ingredient names

    def test_filler_words_are_dropped(self):
        """ "fresh eggs" is read as eggs."""
        page = self.search("fresh eggs")
        self.assertIn("Omelette", page)
        self.assertIn("We read: eggs", page)

    def test_close_typo_is_corrected(self):
        """ "chiken" is read as chicken."""
        add_recipe("Chicken Rice", ["Chicken", "Rice"])
        page = self.search("chiken")
        self.assertIn("Chicken Rice", page)
        self.assertIn("We read: chicken", page)

    def test_synonym_is_mapped(self):
        """ "zucchini" is read as courgettes, the name our recipes use."""
        add_recipe("Courgette Bake", ["Courgettes", "Cheese"])
        page = self.search("zucchini")
        self.assertIn("Courgette Bake", page)
        self.assertIn("We read: courgettes", page)

    def test_eggplant_uses_catalogue_spelling(self):
        """Typing eggplant or eggplants finds recipes that say 'egg plants'."""
        add_recipe("Eggplant Adobo", ["Egg Plants"])

        for typed in ("eggplant", "eggplants"):
            with self.subTest(ingredient=typed):
                page = self.search(typed)
                self.assertIn("We read: egg plants", page)
                self.assertIn("Eggplant Adobo", page)

    def test_unknown_name_is_reported(self):
        """A name we can't read is listed and not used, and the others still match."""
        page = self.search("eggs, xyzzy")
        self.assertIn("Omelette", page)
        self.assertIn("We read: eggs", page)
        self.assertIn("We couldn't read: xyzzy", page)

    def test_only_unknown_names_find_nothing(self):
        """If nothing can be read, the page says so instead of asking for input."""
        page = self.search("xyzzy")
        self.assertIn("We couldn't read: xyzzy", page)
        self.assertIn("No recipes yet", page)

    def test_short_real_word_is_not_changed(self):
        """ "pear" is not turned into "pea" (Alex's review)."""
        add_recipe("Pea Soup", ["Peas", "Ham"])
        page = self.search("pear")
        self.assertNotIn("Pea Soup", page)
        self.assertIn("We couldn't read: pear", page)

    def test_bell_pepper_is_not_read_as_belly(self):
        """ "bell" is not turned into "belly" (Alex's review)."""
        add_recipe("Pork Belly", ["Pork Belly", "Pepper"])
        page = self.search("bell pepper")
        self.assertNotIn("belly pepper", page)

    def test_synonym_works_singular_and_plural(self):
        """ "green onion" and "green onions" both read as spring onions (Alex's review)."""
        add_recipe("Spring Omelette", ["Spring Onions", "Eggs"])
        for typed in ("green onion", "green onions"):
            self.assertIn("We read: spring onions", self.search(typed), typed)

    def test_more_describing_words_are_dropped(self):
        """ "finely chopped onion" is read as onion."""
        add_recipe("Onion Soup", ["Onion", "Butter"])
        self.assertIn("We read: onion", self.search("finely chopped onion"))


if __name__ == "__main__":
    unittest.main()
