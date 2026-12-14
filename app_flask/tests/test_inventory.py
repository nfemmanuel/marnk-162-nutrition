"""Tests for the My Kitchen page (NUT-43).

Each test uses an in-memory database and Flask's test client, so it goes
through the real routes. Ana is logged in; Ben is a second user.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item, list_inventory_items
from app_flask.nutrition.models import Ingredient
from app_flask.nutrition.user_service import create_user


class InventoryPageTest(unittest.TestCase):
    """The /inventory page: list, add, remove."""

    def setUp(self):
        """Make a test app with an in-memory database and log Ana in."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.ana = create_user("ana@example.com", "secret123").id
        self.ben = create_user("ben@example.com", "secret123").id
        self.client = self.app.test_client()
        self.log_in("ana@example.com")

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def log_in(self, email):
        """Log the test client in as this user."""
        self.client.post("/login", data={"email": email, "password": "secret123"})

    def test_page_lists_my_ingredients_alphabetically(self):
        """The page shows my ingredients from A to Z."""
        add_inventory_item(self.ana, "rice")
        add_inventory_item(self.ana, "eggs")

        page = self.client.get("/inventory")

        self.assertEqual(page.status_code, 200)
        text = page.get_data(as_text=True)
        self.assertLess(text.index("eggs"), text.index("rice"))

    def test_page_does_not_show_another_users_ingredients(self):
        """What Ben has in his kitchen never appears on Ana's page."""
        add_inventory_item(self.ben, "saffron")

        page = self.client.get("/inventory")

        self.assertNotIn(b"saffron", page.data)

    def test_empty_kitchen_says_so(self):
        """With nothing added, the page explains what to do."""
        page = self.client.get("/inventory")

        self.assertIn(b"Nothing to cook with?", page.data)
        for category in (
            b"Spices", b"Meat", b"Dairy", b"Fruits", b"Vegetables",
            b"Fish", b"Grains", b"Legumes", b"Fats, nuts, and seeds", b"Other",
        ):
            self.assertNotIn(b"<h3>" + category + b"</h3>", page.data)

    def test_page_groups_and_sorts_inventory_items(self):
        """Catalogue items follow category order and sort by name within a category."""
        for name, category in (
            ("chicken", "Meat"),
            ("beef", "Meat"),
            ("zucchini", "Vegetables"),
            ("carrots", "Vegetables"),
            ("apples", "Fruits"),
        ):
            db.session.add(Ingredient(name=name, category=category))
            add_inventory_item(self.ana, name)
        add_inventory_item(self.ana, "mystery item")

        page = self.client.get("/inventory")
        text = page.get_data(as_text=True)
        meat_section = text.split("<h3>Meat</h3>", 1)[1].split("<h3>Fruits</h3>", 1)[0]
        vegetable_section = text.split("<h3>Vegetables</h3>", 1)[1].split("<h3>Other</h3>", 1)[0]

        self.assertLess(text.index("<h3>Meat</h3>"), text.index("<h3>Fruits</h3>"))
        self.assertLess(text.index("<h3>Fruits</h3>"), text.index("<h3>Vegetables</h3>"))
        self.assertLess(text.index("<h3>Vegetables</h3>"), text.index("<h3>Other</h3>"))
        self.assertLess(meat_section.index("beef"), meat_section.index("chicken"))
        self.assertLess(vegetable_section.index("carrots"), vegetable_section.index("zucchini"))
        self.assertIn("mystery item", text.split("<h3>Other</h3>", 1)[1])

    def test_find_recipes_link(self):
        """Find recipes opens the search that uses the logged-in user's kitchen."""
        page = self.client.get("/inventory")

        self.assertIn(b'<a role="button" href="/cook/inventory">Find recipes</a>', page.data)

    def test_page_needs_login(self):
        """A logged-out visitor is sent to the login page."""
        self.client.post("/logout")

        response = self.client.get("/inventory")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login?next=%2Finventory")

    def test_add_several_at_once(self):
        """Commas and new lines both separate ingredients."""
        response = self.client.post("/inventory", data={"ingredients": "Rice, eggs\nonion"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/inventory")
        self.assertEqual(list_inventory_items(self.ana), ["eggs", "onion", "rice"])

    def test_add_ignores_blanks_and_duplicates(self):
        """Empty entries are skipped and an ingredient I have is not added again."""
        add_inventory_item(self.ana, "rice")

        self.client.post("/inventory", data={"ingredients": "rice, , RICE,\n\n eggs "})

        self.assertEqual(list_inventory_items(self.ana), ["eggs", "rice"])

    def test_add_nothing_says_so(self):
        """Submitting an empty box adds nothing and tells me."""
        page = self.client.post("/inventory", data={"ingredients": " , "}, follow_redirects=True)

        self.assertIn(b"Nothing new to add.", page.data)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_add_needs_login(self):
        """A logged-out add request goes to the login page and stores nothing."""
        self.client.post("/logout")

        response = self.client.post("/inventory", data={"ingredients": "rice"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].startswith("/login"))
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_remove(self):
        """Remove takes the ingredient out of my kitchen and returns to the page."""
        add_inventory_item(self.ana, "rice")
        add_inventory_item(self.ana, "eggs")

        response = self.client.post("/inventory/remove", data={"name": "rice"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/inventory")
        self.assertEqual(list_inventory_items(self.ana), ["eggs"])

    def test_remove_does_not_touch_another_users_kitchen(self):
        """Ana removing an ingredient leaves Ben's copy alone."""
        add_inventory_item(self.ben, "rice")

        self.client.post("/inventory/remove", data={"name": "rice"})

        self.assertEqual(list_inventory_items(self.ben), ["rice"])

    def test_remove_is_post_only(self):
        """Opening the remove address as a link changes nothing."""
        add_inventory_item(self.ana, "rice")

        response = self.client.get("/inventory/remove?name=rice")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(list_inventory_items(self.ana), ["rice"])

    def test_remove_needs_login(self):
        """A logged-out remove request goes to the login page and keeps the ingredient."""
        add_inventory_item(self.ana, "rice")
        self.client.post("/logout")

        response = self.client.post("/inventory/remove", data={"name": "rice"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].startswith("/login"))
        self.assertEqual(list_inventory_items(self.ana), ["rice"])

    def test_kitchen_is_kept_after_logging_out_and_in(self):
        """Ingredients I added are still there when I come back."""
        self.client.post("/inventory", data={"ingredients": "rice"})
        self.client.post("/logout")
        self.log_in("ana@example.com")

        page = self.client.get("/inventory")

        self.assertIn(b"rice", page.data)

    def test_navigation_links_to_the_page_when_logged_in(self):
        """The My kitchen link shows only for a logged-in user."""
        self.assertIn(b'href="/inventory"', self.client.get("/account").data)

        self.client.post("/logout")

        self.assertNotIn(b'href="/inventory"', self.client.get("/login").data)


if __name__ == "__main__":
    unittest.main()
