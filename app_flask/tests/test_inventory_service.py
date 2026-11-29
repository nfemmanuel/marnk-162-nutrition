"""Verify NUT-42 storage rules directly against the database."""

import unittest

from sqlalchemy.exc import IntegrityError

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import (
    add_inventory_item,
    list_inventory_items,
    remove_inventory_item,
)
from app_flask.nutrition.models import InventoryItem
from app_flask.nutrition.user_service import create_user


class InventoryServiceTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)
        db.create_all()
        self.ana = create_user("ana@example.com", "test-password").id
        self.ben = create_user("ben@example.com", "test-password").id

    def test_inventory_survives_a_new_session(self):
        self.assertTrue(add_inventory_item(self.ana, "red onion"))
        db.session.remove()

        self.assertEqual(list_inventory_items(self.ana), ["red onion"])

    def test_add_ignores_blanks_and_normalized_duplicates(self):
        self.assertTrue(add_inventory_item(self.ana, " Tomato "))
        self.assertFalse(add_inventory_item(self.ana, "TOMATO"))
        self.assertFalse(add_inventory_item(self.ana, "   "))
        self.assertEqual(list_inventory_items(self.ana), ["tomato"])

    def test_list_returns_only_the_owners_items_in_order(self):
        add_inventory_item(self.ana, "tomato")
        add_inventory_item(self.ana, "carrot")
        add_inventory_item(self.ben, "rice")

        self.assertEqual(list_inventory_items(self.ana), ["carrot", "tomato"])
        self.assertEqual(list_inventory_items(self.ben), ["rice"])

    def test_remove_leaves_the_other_users_copy_intact(self):
        self.assertTrue(add_inventory_item(self.ana, "tomato"))
        self.assertTrue(add_inventory_item(self.ben, "tomato"))

        self.assertTrue(remove_inventory_item(self.ana, " TOMATO "))
        self.assertFalse(remove_inventory_item(self.ana, "tomato"))
        self.assertEqual(list_inventory_items(self.ana), [])
        self.assertEqual(list_inventory_items(self.ben), ["tomato"])

    def test_add_rejects_an_unknown_user(self):
        self.assertFalse(add_inventory_item(999, "tomato"))
        self.assertEqual(list_inventory_items(999), [])

    def test_database_rejects_duplicate_rows(self):
        db.session.add_all([
            InventoryItem(user_id=self.ana, name="tomato"),
            InventoryItem(user_id=self.ana, name="tomato"),
        ])
        with self.assertRaises(IntegrityError):
            db.session.commit()
        db.session.rollback()
