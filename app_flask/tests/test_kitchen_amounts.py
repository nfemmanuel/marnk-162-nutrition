"""Tests for amounts in My Kitchen (NUT-73).

Each test uses an in-memory database and Flask's test client, so it goes
through the real routes. Ana is logged in; Ben is a second user.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import re
import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import add_missing_columns, db
from app_flask.nutrition.inventory_service import (
    add_inventory_item,
    list_inventory_items,
    list_inventory_rows,
    read_amount,
)
from app_flask.nutrition.models import InventoryItem
from app_flask.nutrition.user_service import create_user
from app_flask.tests.test_cook import add_recipe


class ReadAmountTest(unittest.TestCase):
    """read_amount() checks what the user typed, without a database."""

    def test_blank_means_no_amount(self):
        """An empty box is fine and means "no amount", whatever the unit."""
        self.assertEqual(read_amount("  ", "kg"), (None, None, None))

    def test_whole_and_decimal_numbers(self):
        """Whole numbers, decimals and a decimal comma are all read."""
        self.assertEqual(read_amount("6", "pcs"), (6.0, "pcs", None))
        self.assertEqual(read_amount("0.5", "KG"), (0.5, "kg", None))
        self.assertEqual(read_amount("1,5", "l"), (1.5, "l", None))

    def test_bad_input_is_refused(self):
        """Words, zero, negatives, nan and unknown units each give an error."""
        for quantity, unit in [("six", "pcs"), ("0", "g"), ("-2", "g"), ("nan", "g"), ("2", "spoons")]:
            with self.subTest(quantity=quantity, unit=unit):
                result = read_amount(quantity, unit)
                self.assertEqual(result[:2], (None, None))
                self.assertTrue(result[2])


class KitchenAmountTest(unittest.TestCase):
    """Adding, showing and changing amounts on /inventory."""

    def setUp(self):
        """Make a test app with an in-memory database and log Ana in."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        # read() only knows words from recipes (NUT-64)
        add_recipe("Pantry", ["Rice", "Eggs", "Onion", "Butter"])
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

    def item(self, user_id, name):
        """Return one stored kitchen item, read fresh from the database."""
        db.session.expire_all()
        return db.session.get(InventoryItem, (user_id, name))

    def test_add_without_amount(self):
        """Adding with an empty amount box works like before."""
        self.client.post("/inventory", data={"ingredients": "rice", "quantity": "", "unit": "pcs"})

        self.assertIsNone(self.item(self.ana, "rice").quantity)

    def test_add_with_amount_is_shown(self):
        """An amount typed with one ingredient is stored and shown as "eggs · 6 pcs"."""
        self.client.post("/inventory", data={"picked": "eggs", "quantity": "6", "unit": "pcs"})

        self.assertEqual(self.item(self.ana, "eggs").amount(), "6 pcs")
        page = self.client.get("/inventory").get_data(as_text=True)
        self.assertIn('eggs · <span class="amount">6 pcs</span>', page)

    def test_amount_with_several_ingredients_is_refused(self):
        """One amount can't belong to several ingredients, so nothing is added."""
        page = self.client.post(
            "/inventory",
            data={"ingredients": "rice, eggs", "quantity": "2", "unit": "kg"},
            follow_redirects=True,
        )

        self.assertIn(b"one ingredient at a time", page.data)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_amount_for_an_item_i_have_updates_it(self):
        """Adding eggs with an amount when I already have eggs changes their amount."""
        add_inventory_item(self.ana, "eggs")

        self.client.post("/inventory", data={"picked": "Eggs", "quantity": "12", "unit": "pcs"})

        self.assertEqual(self.item(self.ana, "eggs").amount(), "12 pcs")

    def test_amount_without_an_ingredient_is_refused(self):
        """An amount with no ingredient name adds nothing and says why."""
        page = self.client.post("/inventory", data={"quantity": "3", "unit": "kg"}, follow_redirects=True)

        self.assertIn(b"one ingredient at a time", page.data)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_add_with_bad_amount_is_refused(self):
        """A negative amount adds nothing and says why."""
        page = self.client.post(
            "/inventory", data={"ingredients": "rice", "quantity": "-1", "unit": "g"}, follow_redirects=True
        )

        self.assertIn(b"more than 0", page.data)
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_saving_prefilled_amount_preserves_precision(self):
        """Saving the edit form unchanged keeps all stored digits."""
        add_inventory_item(self.ana, "brown rice", 1.234567, "kg")
        page = self.client.get("/inventory").get_data(as_text=True)
        field = re.search(r'<input[^>]*id="amount-1"[^>]*value="([^"]*)"', page)
        self.assertIsNotNone(field)

        response = self.client.post(
            "/inventory/amount",
            data={"name": "brown rice", "quantity": field.group(1), "unit": "kg"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item(self.ana, "brown rice").quantity, 1.234567)

    def test_edit_amount(self):
        """The edit form changes the amount, and an empty box clears it."""
        add_inventory_item(self.ana, "rice")

        self.client.post("/inventory/amount", data={"name": "rice", "quantity": "500", "unit": "g"})
        self.assertEqual(self.item(self.ana, "rice").amount(), "500 g")

        self.client.post("/inventory/amount", data={"name": "rice", "quantity": "", "unit": "g"})
        self.assertEqual(self.item(self.ana, "rice").amount(), "")

    def test_edit_with_bad_input_keeps_the_old_amount(self):
        """Text that isn't a number, or an unknown unit, changes nothing."""
        add_inventory_item(self.ana, "rice", 2, "kg")

        for quantity, unit in [("lots", "kg"), ("3", "bags")]:
            page = self.client.post(
                "/inventory/amount",
                data={"name": "rice", "quantity": quantity, "unit": unit},
                follow_redirects=True,
            )
            self.assertEqual(page.status_code, 200)
            self.assertEqual(self.item(self.ana, "rice").amount(), "2 kg")

    def test_cannot_edit_another_users_item(self):
        """Ana's edit form only reaches Ana's kitchen, so Ben's rice keeps its amount."""
        add_inventory_item(self.ben, "rice", 1, "kg")

        page = self.client.post(
            "/inventory/amount",
            data={"name": "rice", "quantity": "9", "unit": "kg"},
            follow_redirects=True,
        )

        self.assertIn(b"not in your kitchen", page.data)
        self.assertEqual(self.item(self.ben, "rice").amount(), "1 kg")
        self.assertIsNone(self.item(self.ana, "rice"))

    def test_edit_is_post_only(self):
        """Opening the edit address as a link changes nothing."""
        add_inventory_item(self.ana, "rice", 1, "kg")

        response = self.client.get("/inventory/amount?name=rice&quantity=5&unit=kg")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.item(self.ana, "rice").amount(), "1 kg")

    def test_matching_ignores_amounts(self):
        """Recipe search from My Kitchen gets the same names, with or without amounts."""
        add_inventory_item(self.ana, "eggs", 6, "pcs")
        add_inventory_item(self.ana, "rice")

        self.assertEqual(list_inventory_items(self.ana), ["eggs", "rice"])
        self.assertEqual([row.name for row in list_inventory_rows(self.ana)], ["eggs", "rice"])


class AddMissingColumnsTest(unittest.TestCase):
    """init-db adds the new columns to a database made before NUT-73."""

    def setUp(self):
        """Make a test app whose inventory table has only the old two columns."""
        self.app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        db.session.execute(db.text("DROP TABLE inventory_items"))
        db.session.execute(db.text(
            "CREATE TABLE inventory_items (user_id INTEGER, name VARCHAR(120), PRIMARY KEY (user_id, name))"
        ))
        db.session.execute(db.text("INSERT INTO inventory_items VALUES (1, 'rice')"))
        db.session.commit()

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def test_old_rows_are_kept_with_no_amount(self):
        """The columns are added once, and the old item stays with no amount."""
        self.assertEqual(add_missing_columns(), ["inventory_items.quantity", "inventory_items.unit"])
        self.assertEqual(add_missing_columns(), [])

        rice = db.session.get(InventoryItem, (1, "rice"))
        self.assertEqual(rice.amount(), "")


if __name__ == "__main__":
    unittest.main()
