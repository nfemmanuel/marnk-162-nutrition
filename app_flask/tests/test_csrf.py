"""CSRF protection tests for every form that changes data (NUT-56).

These tests turn CSRF checking on. The other test files turn it off, so they
can post forms without first reading a token from a page.
"""

import re
import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db

TOKEN = re.compile(rb'name="csrf_token" value="([^"]+)"')


class CsrfTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": True,
            }
        )
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.app_context.pop()

    def token_from(self, path):
        page = self.client.get(path)
        match = TOKEN.search(page.data)
        self.assertIsNotNone(match, f"{path} has no csrf_token field")
        return match.group(1).decode()

    def test_posts_without_a_token_are_rejected(self):
        for path in [
            "/register",
            "/login",
            "/logout",
            "/inventory",
            "/inventory/remove",
            "/saved/1",
            "/saved/1/remove",
        ]:
            with self.subTest(path=path):
                response = self.client.post(path, data={})
                self.assertEqual(response.status_code, 400)

    def test_bad_token_shows_a_friendly_page(self):
        """An expired or wrong token explains what to do, in the site layout (NUT-61)."""
        response = self.client.post("/login", data={"csrf_token": "old"})
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("This form expired", page)
        self.assertIn("<nav>", page)

    def test_register_and_login_work_with_the_page_token(self):
        token = self.token_from("/register")
        response = self.client.post(
            "/register",
            data={
                "email": "ana@example.com",
                "password": "secret123",
                "csrf_token": token,
            },
        )
        self.assertEqual(response.status_code, 302)

        token = self.token_from("/login")
        response = self.client.post(
            "/login",
            data={
                "email": "ana@example.com",
                "password": "secret123",
                "csrf_token": token,
            },
        )
        self.assertEqual(response.status_code, 302)

    def test_signed_in_pages_put_a_token_in_their_forms(self):
        token = self.token_from("/register")
        self.client.post(
            "/register",
            data={"email": "ana@example.com", "password": "secret123", "csrf_token": token},
        )
        token = self.token_from("/login")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123", "csrf_token": token},
        )

        # The logout form is in base.html, so every signed-in page has it
        token = self.token_from("/inventory")
        response = self.client.post(
            "/inventory", data={"ingredients": "rice", "csrf_token": token}
        )
        self.assertNotEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
