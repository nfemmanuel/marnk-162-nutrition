"""Check startup and login with the production and local configurations."""

import os
import unittest
from unittest.mock import patch

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.user_service import create_user


class AppConfigTest(unittest.TestCase):
    def create_test_app(self, environment):
        with patch.dict(os.environ, environment, clear=True):
            return create_app(
                {
                    "TESTING": True,
                    "SQLALCHEMY_DATABASE_URI": "sqlite://",
                    # These tests POST directly to login. CSRF has its own tests.
                    "WTF_CSRF_ENABLED": False,
                }
            )

    def sign_in(self, app, origin):
        email = "ana@example.com"
        password = "password123"
        with app.app_context():
            db.create_all()
            create_user(email, password)

        client = app.test_client()
        response = client.post(
            "/login",
            base_url=origin,
            data={"email": email, "password": password},
        )
        self.assertEqual(response.status_code, 302)
        cookie = client.get_cookie(app.config["SESSION_COOKIE_NAME"])
        self.assertIsNotNone(cookie)
        self.assertEqual(client.get("/account", base_url=origin).status_code, 200)
        return cookie

    def test_production_rejects_missing_blank_and_development_keys(self):
        for key in (None, "", "   ", "dev", " dev "):
            with self.subTest(key=key):
                environment = {"NUTRITION_ENV": "production"}
                if key is not None:
                    environment["SECRET_KEY"] = key

                with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
                    self.create_test_app(environment)

    def test_production_login_uses_https_cookie_settings(self):
        app = self.create_test_app(
            {
                "NUTRITION_ENV": "production",
                "SECRET_KEY": "configured-test-key",
            }
        )
        self.assertEqual(app.config["SECRET_KEY"], "configured-test-key")
        cookie = self.sign_in(app, "https://localhost")

        self.assertTrue(cookie.secure)
        self.assertTrue(cookie.http_only)
        self.assertEqual(cookie.same_site, "Lax")

    def test_local_login_works_over_http_without_setting_a_key(self):
        app = self.create_test_app({})
        cookie = self.sign_in(app, "http://localhost")

        self.assertFalse(cookie.secure)
