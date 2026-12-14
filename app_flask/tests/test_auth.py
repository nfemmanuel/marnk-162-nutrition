"""Behavior tests for the complete browser-facing authentication flow.

Each test uses an in-memory SQLite database and Flask's test client, so it
exercises the real routes without touching the development database.
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.models import User
from app_flask.nutrition.user_service import create_user


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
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

    def test_guest_can_read_privacy_policy_from_login(self):
        """Visitors can check storage and external requests before signing in."""
        login_page = self.client.get("/login")
        self.assertIn(b'href="/privacy">Privacy policy</a>', login_page.data)

        policy = self.client.get("/privacy")
        self.assertEqual(policy.status_code, 200)
        self.assertIn(b"<h2>Privacy policy</h2>", policy.data)
        self.assertIn(b"web host's access logs", policy.data)
        for provider in (b"TheMealDB", b"jsDelivr", b"Google Fonts"):
            self.assertIn(provider, policy.data)

    def test_privacy_note_before_registering_and_on_account(self):
        """Show the shared notice before submission and beside account controls."""
        register_page = self.client.get("/register")
        link = b'href="/privacy">Privacy policy</a>'
        self.assertLess(register_page.data.index(link), register_page.data.index(b'type="submit"'))

        create_user("ana@example.com", "secret123")
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})
        account_page = self.client.get("/account")

        for page in (register_page, account_page):
            with self.subTest(page=page.request.path):
                self.assertEqual(page.status_code, 200)
                self.assertIn(b"We store your email and a password hash for sign-in", page.data)
                self.assertIn(b"anyone with your search link can see what you typed", page.data)
                self.assertIn(b"saved recipes, My Kitchen and To buy lists", page.data)
                self.assertIn(link, page.data)

        self.assertIn(b'href="/account/delete"', account_page.data)
        self.assertIn(b"Delete my account", self.client.get("/privacy").data)
        self.assertEqual(self.client.get("/account/delete").status_code, 200)

    def test_register(self):
        registration_response = self.client.post(
            "/register",
            data={"email": "  ANA@EXAMPLE.COM ", "password": "secret123"},
        )

        saved_user = db.session.execute(
            db.select(User).filter_by(email="ana@example.com")
        ).scalar_one()
        self.assertEqual(registration_response.status_code, 302)
        self.assertEqual(registration_response.headers["Location"], "/login")
        login_page = self.client.get(registration_response.headers["Location"])
        self.assertIn(
            b"Account created. Please log in.", login_page.data
        )
        self.assertNotEqual(saved_user.password_hash, "secret123")

    def test_register_explains_missing_fields(self):
        for email, password in (("", "secret123"), ("ana@example.com", "")):
            with self.subTest(email=email):
                response = self.client.post(
                    "/register", data={"email": email, "password": password}
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Email and password are required.", response.data)
                self.assertIn(f'value="{email}"'.encode(), response.data)

        self.assertIsNone(db.session.execute(db.select(User)).scalar_one_or_none())

    def test_register_rejects_short_password(self):
        registration_response = self.client.post(
            "/register",
            data={"email": "ana@example.com", "password": "short"},
        )

        self.assertEqual(registration_response.status_code, 200)
        self.assertIn(
            b"Password must be at least 8 characters.",
            registration_response.data,
        )
        self.assertIn(b'value="ana@example.com"', registration_response.data)
        self.assertNotIn(b'value="short"', registration_response.data)
        self.assertIsNone(db.session.execute(db.select(User)).scalar_one_or_none())

        corrected_response = self.client.post(
            "/register",
            data={"email": "ana@example.com", "password": "secret123"},
        )

        self.assertEqual(corrected_response.status_code, 302)
        self.assertEqual(corrected_response.headers["Location"], "/login")

    def test_register_rejects_invalid_email(self):
        registration_response = self.client.post(
            "/register",
            data={"email": "123@1", "password": "secret123"},
            follow_redirects=True,
        )

        self.assertEqual(registration_response.status_code, 200)
        self.assertIn(
            b"Enter a valid email address.", registration_response.data
        )
        self.assertIn(b'value="123@1"', registration_response.data)
        self.assertNotIn(b'value="secret123"', registration_response.data)
        self.assertIsNone(db.session.execute(db.select(User)).scalar_one_or_none())

    def test_register_rejects_existing_email_regardless_of_case(self):
        create_user("ana@example.com", "original-password")

        registration_response = self.client.post(
            "/register",
            data={"email": "  ANA@EXAMPLE.COM ", "password": "new-password"},
            follow_redirects=True,
        )

        saved_users = db.session.execute(db.select(User)).scalars().all()
        self.assertEqual(registration_response.status_code, 200)
        self.assertIn(
            b"An account with that email already exists.",
            registration_response.data,
        )
        self.assertIn(b'value="  ANA@EXAMPLE.COM "', registration_response.data)
        self.assertNotIn(b'value="new-password"', registration_response.data)
        self.assertEqual(len(saved_users), 1)
        self.assertTrue(saved_users[0].check_password("original-password"))

    def test_login_with_correct_password(self):
        create_user("ana@example.com", "secret123")

        login_response = self.client.post(
            "/login",
            data={"email": "ANA@EXAMPLE.COM", "password": "secret123"},
        )

        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.headers["Location"], "/cook")
        cook_page = self.client.get(login_response.headers["Location"])
        self.assertEqual(cook_page.status_code, 200)
        self.assertIn(b"What can I cook?", cook_page.data)

    def test_authenticated_home_hides_login_and_register_links(self):
        create_user("ana@example.com", "secret123")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )

        home_page = self.client.get("/")

        self.assertEqual(home_page.status_code, 200)
        self.assertNotIn(b'href="/login"', home_page.data)
        self.assertNotIn(b'href="/register"', home_page.data)
        self.assertIn(b"Log out", home_page.data)

    def test_authenticated_login_page_redirects_to_cook(self):
        create_user("ana@example.com", "secret123")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )

        login_page = self.client.get("/login")

        self.assertEqual(login_page.status_code, 302)
        self.assertEqual(login_page.headers["Location"], "/cook")

    def test_login_with_incorrect_password(self):
        create_user("ana@example.com", "secret123")

        message = b"Incorrect email or password."

        for email in ("ana@example.com", "unknown@example.com"):
            with self.subTest(email=email):
                failed_login = self.client.post(
                    "/login", data={"email": email, "password": "wrong"}
                )

                self.assertEqual(failed_login.status_code, 200)
                form_start = failed_login.data.index(b"<form")
                form_end = failed_login.data.index(b"</form>", form_start)
                self.assertIn(message, failed_login.data[form_start:form_end])
                self.assertEqual(failed_login.data.count(message), 1)

                account_response = self.client.get("/account")
                self.assertEqual(account_response.status_code, 302)
                self.assertEqual(
                    account_response.headers["Location"], "/login?next=%2Faccount"
                )

        corrected_login = self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )
        self.assertEqual(corrected_login.status_code, 302)
        self.assertEqual(self.client.get("/account").status_code, 200)

    def test_logout(self):
        create_user("ana@example.com", "secret123")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )

        logout_response = self.client.post("/logout")

        self.assertEqual(logout_response.status_code, 302)
        self.assertEqual(logout_response.headers["Location"], "/login")
        login_page = self.client.get(logout_response.headers["Location"])
        self.assertIn(b"You have been logged out.", login_page.data)

        account_response = self.client.get("/account")
        self.assertEqual(account_response.status_code, 302)
        self.assertEqual(
            account_response.headers["Location"], "/login?next=%2Faccount"
        )


if __name__ == "__main__":
    unittest.main()
