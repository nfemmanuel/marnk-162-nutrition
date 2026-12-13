"""Tests for reading the names added to My Kitchen (NUT-64).

Each test uses an in-memory database and Flask's test client, so it goes
through the real routes. Ana is logged in. Two recipes give read() its words.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import html
import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.models import Food, Ingredient
from app_flask.nutrition.inventory_service import (
    add_inventory_item,
    list_inventory_items,
    list_inventory_rows,
)
from app_flask.nutrition.user_service import create_user
from app_flask.tests.test_cook import add_recipe

UNREAD = "We couldn't read: zzzqq. Try another name for it."


class KitchenReadingTest(unittest.TestCase):
    """Names added in My Kitchen go through reading.read() like the search box."""

    def setUp(self):
        """Make a test app with two recipes and log Ana in."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        add_recipe("Omelette", ["Eggs", "Butter"])
        add_recipe("Chicken Rice", ["Chicken", "Rice"])
        self.ana = create_user("ana@example.com", "secret123").id
        self.client = self.app.test_client()
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def add(self, **data):
        """Post to the add form and return the page it redirects to, as text."""
        page = self.client.post("/inventory", data=data, follow_redirects=True)
        return html.unescape(page.get_data(as_text=True))

    def test_unreadable_name_is_not_stored(self):
        """A name we can't read is not saved, and the page says so."""
        page = self.add(ingredients="zzzqq")

        self.assertIn(UNREAD, page)
        self.assertNotIn("Added", page)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_typo_is_stored_as_our_name(self):
        """ "chiken" is saved as chicken."""
        page = self.add(ingredients="chiken")

        self.assertEqual(list_inventory_items(self.ana), ["chicken"])
        self.assertIn("Added 1 ingredient.", page)
        self.assertNotIn("couldn't read", page)

    def test_mix_keeps_the_good_name_and_reports_the_bad_one(self):
        """The name that reads is saved; the one that doesn't is listed."""
        page = self.add(ingredients="eggs, zzzqq")

        self.assertEqual(list_inventory_items(self.ana), ["eggs"])
        self.assertIn("Added 1 ingredient.", page)
        self.assertIn(UNREAD, page)

    def test_amount_is_kept_on_a_read_name(self):
        """An amount typed with "chiken" ends up on chicken."""
        self.add(picked="chiken", quantity="6", unit="pcs")

        self.assertEqual([(row.name, row.amount()) for row in list_inventory_rows(self.ana)], [("chicken", "6 pcs")])

    def test_amount_with_an_unreadable_name_stores_nothing(self):
        """An amount can't rescue a name we can't read."""
        page = self.add(ingredients="zzzqq", quantity="6", unit="pcs")

        self.assertIn(UNREAD, page)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_kitchen_search_reports_old_unreadable_items(self):
        """Junk saved before NUT-64 is reported, and the good items still match."""
        add_inventory_item(self.ana, "zzzqq")
        add_inventory_item(self.ana, "eggs")
        add_inventory_item(self.ana, "butter")

        page = html.unescape(self.client.get("/cook/inventory").get_data(as_text=True))

        self.assertIn("We couldn't read: zzzqq", page)
        self.assertIn("Omelette", page)

    def test_kitchen_search_reads_stored_names(self):
        """A stored name is matched by its read form."""
        add_inventory_item(self.ana, "chiken")

        page = self.client.get("/cook/inventory").get_data(as_text=True)

        self.assertIn("Chicken Rice", page)
        self.assertNotIn("couldn", page)

    def add_catalogue(self):
        """Give "tomatoes" and "diced tomatoes" their own catalogue rows and food IDs."""
        for fdc_id, name in ((111, "tomatoes"), (222, "diced tomatoes")):
            db.session.add(Food(fdc_id=fdc_id, description=name, calories=1, protein=1, carbs=1, fat=1))
            db.session.add(Ingredient(name=name, fdc_id=fdc_id))
        db.session.commit()

    def test_exact_catalogue_name_is_not_read_into_another(self):
        """Diced tomatoes (400 g) must not overwrite tomatoes (3 pcs)."""
        self.add_catalogue()
        self.add(ingredients="tomatoes", quantity="3", unit="pcs")

        self.add(ingredients="Diced Tomatoes ", quantity="400", unit="g")

        rows = {row.name: (row.quantity, row.unit) for row in list_inventory_rows(self.ana)}
        self.assertEqual(rows["tomatoes"], (3, "pcs"))
        self.assertEqual(rows["diced tomatoes"], (400, "g"))

    def test_exact_names_keep_their_order_beside_read_names(self):
        """Exact catalogue names stay as typed while the others are read."""
        self.add_catalogue()

        self.add(ingredients="diced tomatoes, chiken, tomatoes")

        self.assertEqual(
            sorted(list_inventory_items(self.ana)), ["chicken", "diced tomatoes", "tomatoes"]
        )

    def test_repeated_unreadable_name_is_reported_once(self):
        """The couldn't-read message lists each name once, in first-seen order."""
        page = self.add(ingredients="zzzqq, eggs, zzzqq")

        self.assertIn(UNREAD, page)

    def test_kitchen_search_keeps_exact_catalogue_names(self):
        """A stored catalogue name is matched as it is, not by its read form."""
        self.add_catalogue()
        add_recipe("Tomato Soup", ["diced tomatoes"])
        add_recipe("Tomato Salad", ["tomatoes"])
        add_inventory_item(self.ana, "diced tomatoes")

        page = self.client.get("/cook/inventory").get_data(as_text=True)

        self.assertIn("Tomato Soup", page)
        self.assertNotIn("Tomato Salad", page)


if __name__ == "__main__":
    unittest.main()
