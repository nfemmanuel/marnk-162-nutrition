"""Tests for deleting an account with its saved recipes and kitchen (NUT-57).

Ana and Ben both save the same recipe and keep the same ingredient. Ben is
logged in and deletes his account; Ana's data and the recipe must stay.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from flask import g

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item, list_inventory_items
from app_flask.nutrition.models import InventoryItem, Recipe, SavedRecipe, User
from app_flask.nutrition.saved_service import list_saved_recipes, save_recipe
from app_flask.nutrition.user_service import create_user, delete_user, get_user_by_email


class DeleteAccountTest(unittest.TestCase):
    """The /account/delete page and the delete_user() service."""

    def setUp(self):
        """Make a test app with two users who share a recipe and an ingredient."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.ana = create_user("ana@example.com", "secret123").id
        self.ben = create_user("ben@example.com", "secret123").id

        recipe = Recipe(name="Omelette", source="test", source_id="1", source_url="")
        db.session.add(recipe)
        db.session.commit()
        self.omelette = recipe.id
        for user_id in (self.ana, self.ben):
            save_recipe(user_id, self.omelette)
            add_inventory_item(user_id, "eggs")

        self.client = self.app.test_client()
        self.log_in(self.client, "ben@example.com")

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def forget_cached_user(self):
        """Make the next request load the user from its own session cookie.

        The test keeps one app context open, and Flask-Login caches the
        current user in ``g`` there, so without this every client would
        share whoever logged in last.
        """
        g.pop("_login_user", None)

    def log_in(self, client, email):
        """Log a test client in and return the response."""
        self.forget_cached_user()
        return client.post("/login", data={"email": email, "password": "secret123"})

    def delete_ben(self, password="secret123"):
        """Send the confirmation form as Ben and return the response."""
        return self.client.post("/account/delete", data={"password": password})

    def test_account_page_links_to_delete(self):
        """The account page offers the delete action."""
        page = self.client.get("/account")

        self.assertIn(b'href="/account/delete"', page.data)

    def test_confirm_page_says_what_is_deleted(self):
        """The confirmation names the data, says it's permanent and can be cancelled."""
        page = self.client.get("/account/delete")

        self.assertEqual(page.status_code, 200)
        text = page.get_data(as_text=True)
        self.assertIn("ben@example.com", text)
        self.assertIn("saved recipes", text)
        self.assertIn("My kitchen", text)
        self.assertIn("can't undo", text)
        self.assertIn('href="/account">Cancel', text)

    def test_cancel_changes_nothing(self):
        """Opening the page and following Cancel leaves Ben's account as it was."""
        self.client.get("/account/delete")

        page = self.client.get("/account")

        self.assertIn(b"You are logged in as ben@example.com.", page.data)
        self.assertEqual(len(list_saved_recipes(self.ben)), 1)
        self.assertEqual(list_inventory_items(self.ben), ["eggs"])

    def test_delete_needs_login(self):
        """A logged-out visitor is sent to log in and nothing is deleted."""
        self.client.post("/logout")

        response = self.client.post("/account/delete", data={"password": "secret123"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].startswith("/login"))
        self.assertEqual(len(db.session.execute(db.select(User)).scalars().all()), 2)

    def test_wrong_password_keeps_everything(self):
        """A wrong password shows a message and deletes nothing."""
        response = self.delete_ben(password="wrong-password")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Incorrect password. Nothing was deleted.", response.data)
        self.assertIsNotNone(get_user_by_email("ben@example.com"))
        self.assertEqual(len(list_saved_recipes(self.ben)), 1)
        self.assertEqual(list_inventory_items(self.ben), ["eggs"])

    def test_delete_removes_only_my_data(self):
        """Ben's user, saved recipe and kitchen go; Ana's and the recipe stay."""
        response = self.delete_ben()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        self.assertIsNone(get_user_by_email("ben@example.com"))
        ben_saved = db.select(SavedRecipe).where(SavedRecipe.user_id == self.ben)
        ben_kitchen = db.select(InventoryItem).where(InventoryItem.user_id == self.ben)
        self.assertEqual(db.session.execute(ben_saved).scalars().all(), [])
        self.assertEqual(db.session.execute(ben_kitchen).scalars().all(), [])

        self.assertIsNotNone(get_user_by_email("ana@example.com"))
        self.assertEqual([r.id for r in list_saved_recipes(self.ana)], [self.omelette])
        self.assertEqual(list_inventory_items(self.ana), ["eggs"])
        self.assertIsNotNone(db.session.get(Recipe, self.omelette))

    def test_form_cannot_pick_another_user(self):
        """Only the logged-in account is deleted, whatever the form sends."""
        self.client.post(
            "/account/delete", data={"password": "secret123", "user_id": str(self.ana)}
        )

        self.assertIsNone(get_user_by_email("ben@example.com"))
        self.assertIsNotNone(get_user_by_email("ana@example.com"))

    def test_after_delete_signed_out_and_old_login_fails(self):
        """Ben lands on a public page, is logged out, and can't log in again."""
        home = self.client.post(
            "/account/delete", data={"password": "secret123"}, follow_redirects=True
        )
        self.assertIn(b"Your account and everything you saved have been deleted.", home.data)

        self.forget_cached_user()
        account = self.client.get("/account")
        self.assertEqual(account.status_code, 302)

        self.forget_cached_user()
        login = self.client.post(
            "/login",
            data={"email": "ben@example.com", "password": "secret123"},
            follow_redirects=True,
        )
        self.assertIn(b"Incorrect email or password.", login.data)

    def test_old_session_cannot_open_a_new_account_with_the_same_id(self):
        """Ben's other browser stays locked out after Cara gets Ben's old ID."""
        other_browser = self.app.test_client()
        self.log_in(other_browser, "ben@example.com")
        self.forget_cached_user()
        self.assertEqual(other_browser.get("/account").status_code, 200)

        self.forget_cached_user()
        self.delete_ben()
        cara = create_user("cara@example.com", "secret123").id

        # SQLite reuses the highest deleted ID, which is the case this test is about
        self.assertEqual(cara, self.ben)
        self.forget_cached_user()
        response = other_browser.get("/account")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].startswith("/login"))

    def test_delete_user_unknown_id(self):
        """Deleting a user that doesn't exist changes nothing and returns False."""
        self.assertFalse(delete_user(999))
        self.assertEqual(len(db.session.execute(db.select(User)).scalars().all()), 2)


if __name__ == "__main__":
    unittest.main()
