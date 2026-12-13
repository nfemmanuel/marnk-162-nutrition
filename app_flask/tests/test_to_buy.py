"""Tests for the to-buy list (NUT-74).

Each test uses an in-memory database and Flask's test client, so it goes
through the real routes. Ana is logged in; Ben is a second user. The recipe
needs chicken, rice, onion and salt; salt is a staple, so it is never missing.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item, list_inventory_items
from app_flask.nutrition.models import Recipe, RecipeIngredient
from app_flask.nutrition.shopping_service import add_shopping_items, list_shopping_items
from app_flask.nutrition.user_service import create_user, delete_user


class ToBuyTest(unittest.TestCase):
    """Adding a recipe's missing ingredients, and the /to-buy page."""

    def setUp(self):
        """Make a test app with one recipe, two users, and log Ana in."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        recipe = Recipe(name="Chicken Rice", source="test", source_id="chicken-rice", source_url="")
        recipe.ingredients.extend(
            RecipeIngredient(name=name, amount="1") for name in ["Chicken", "Rice", "Onion", "Salt"]
        )
        db.session.add(recipe)
        db.session.commit()
        self.recipe_url = f"/recipes/{recipe.id}"
        self.add_url = f"/to-buy/recipe/{recipe.id}"
        self.ana = create_user("ana@example.com", "secret123").id
        self.ben = create_user("ben@example.com", "secret123").id
        self.client = self.app.test_client()
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def test_recipe_page_shows_what_is_missing(self):
        """With rice at home, the button lists chicken and onion, not salt."""
        add_inventory_item(self.ana, "rice")

        page = self.client.get(self.recipe_url).get_data(as_text=True)

        self.assertIn("Missing from your kitchen: chicken, onion", page)
        self.assertIn(f'action="{self.add_url}"', page)

    def test_add_missing_puts_them_on_the_list(self):
        """One click adds every missing ingredient and goes back to the recipe."""
        add_inventory_item(self.ana, "rice")

        response = self.client.post(self.add_url)

        self.assertEqual(response.headers["Location"], self.recipe_url)
        self.assertEqual(list_shopping_items(self.ana), ["chicken", "onion"])

    def test_adding_twice_does_not_duplicate(self):
        """A second click, or a name already on the list, adds nothing new."""
        add_shopping_items(self.ana, ["onion"])

        self.client.post(self.add_url)
        page = self.client.post(self.add_url, follow_redirects=True)

        self.assertIn(b"already on your to-buy list", page.data)
        self.assertEqual(list_shopping_items(self.ana), ["chicken", "onion", "rice"])

    def test_nothing_missing(self):
        """With everything at home, there is no button and nothing is added."""
        for name in ["chicken", "rice", "onion"]:
            add_inventory_item(self.ana, name)

        page = self.client.get(self.recipe_url)
        self.assertIn(b"You have everything for this recipe.", page.data)

        self.client.post(self.add_url)
        self.assertEqual(list_shopping_items(self.ana), [])

    def test_unknown_recipe_is_not_found(self):
        """Adding from a recipe that doesn't exist gives 404."""
        self.assertEqual(self.client.post("/to-buy/recipe/999").status_code, 404)

    def test_page_lists_items(self):
        """The nav links to /to-buy, which lists my items from A to Z."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        page = self.client.get("/to-buy").get_data(as_text=True)

        self.assertIn('href="/to-buy">To buy</a>', page)
        self.assertLess(page.index("chicken"), page.index("rice"))

    def test_remove(self):
        """Remove takes an item off the list without adding it to the kitchen."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        self.client.post("/to-buy/remove", data={"name": "rice"})

        self.assertEqual(list_shopping_items(self.ana), ["chicken"])
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_bought_moves_item_into_kitchen(self):
        """Bought takes the item off the list and puts it in My Kitchen."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        page = self.client.post("/to-buy/bought", data={"name": "rice"}, follow_redirects=True)

        self.assertIn(b"rice is in your kitchen now.", page.data)
        self.assertEqual(list_shopping_items(self.ana), ["chicken"])
        self.assertEqual(list_inventory_items(self.ana), ["rice"])

    def test_bought_keeps_an_existing_kitchen_item(self):
        """Buying something already in the kitchen keeps its amount and only clears the list."""
        add_inventory_item(self.ana, "rice", 1, "kg")
        add_shopping_items(self.ana, ["rice"])

        self.client.post("/to-buy/bought", data={"name": "rice"})

        self.assertEqual(list_shopping_items(self.ana), [])
        self.assertIn(b"rice \xc2\xb7 <span class=\"amount\">1 kg</span>", self.client.get("/inventory").data)

    def test_lists_are_private(self):
        """Ana never sees Ben's list, and her buttons never change it."""
        add_shopping_items(self.ben, ["saffron", "rice"])

        self.assertNotIn(b"saffron", self.client.get("/to-buy").data)
        self.client.post("/to-buy/remove", data={"name": "rice"})
        self.client.post("/to-buy/bought", data={"name": "saffron"})

        self.assertEqual(list_shopping_items(self.ben), ["rice", "saffron"])
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_signed_out_visitor_is_asked_to_log_in(self):
        """A guest sees a login prompt on the recipe, and the list pages need login."""
        self.client.post("/logout")

        page = self.client.get(self.recipe_url).get_data(as_text=True)
        self.assertIn("to put what you're missing on a to-buy list", page)
        self.assertNotIn(f'action="{self.add_url}"', page)

        for response in [self.client.get("/to-buy"), self.client.post(self.add_url)]:
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.headers["Location"].startswith("/login"))
        self.assertEqual(list_shopping_items(self.ana), [])

    def test_buttons_are_post_only(self):
        """Opening the change addresses as links changes nothing."""
        add_shopping_items(self.ana, ["rice"])

        self.assertEqual(self.client.get(self.add_url).status_code, 405)
        self.assertEqual(self.client.get("/to-buy/bought?name=rice").status_code, 405)
        self.assertEqual(list_shopping_items(self.ana), ["rice"])

    def test_deleting_an_account_deletes_its_list(self):
        """delete_user() removes Ana's list and leaves Ben's alone."""
        add_shopping_items(self.ana, ["rice"])
        add_shopping_items(self.ben, ["rice"])

        self.assertTrue(delete_user(self.ana))

        self.assertEqual(list_shopping_items(self.ana), [])
        self.assertEqual(list_shopping_items(self.ben), ["rice"])


if __name__ == "__main__":
    unittest.main()
