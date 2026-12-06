"""Tests for friendly application error pages."""

import unittest

from app_flask.nutrition import create_app


class ErrorPageTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {"SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://"}
        )
        self.client = self.app.test_client()

    def assert_error_page(self, response, status_code, message):
        self.assertEqual(response.status_code, status_code)
        self.assertIn(b"<header>", response.data)
        self.assertIn(b"style.css", response.data)
        self.assertIn(message, response.data)
        self.assertIn(b"Return to the home page", response.data)

    def test_not_found_page(self):
        response = self.client.get("/does-not-exist")

        self.assert_error_page(response, 404, b"Page not found")

    def test_method_not_allowed_page(self):
        response = self.client.post("/")

        self.assert_error_page(response, 405, b"That action isn't allowed")

    def test_internal_server_error_page(self):
        @self.app.route("/test-error")
        def raise_error():
            raise RuntimeError("test exception")

        response = self.client.get("/test-error")

        self.assert_error_page(response, 500, b"Something went wrong")


if __name__ == "__main__":
    unittest.main()
