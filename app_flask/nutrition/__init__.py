"""Build and configure independent Nutrition App instances.

The application factory connects extensions and blueprints in one place. The
server receives one app instance, while each test can create an isolated one.
"""

import os

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError, CSRFProtect

from .auth import auth_blueprint, login_manager
from .cook import cook_bp
from .db import db, init_db_command
from .home import home_bp
from .inventory import inventory_blueprint
from .macros import seed_ingredients_command
from .recipes import recipes_bp
from .saved import saved_blueprint
from .seed import seed_recipes_command
from .shopping import shopping_blueprint
from . import models  # noqa: F401  (loads the tables so the database knows about them)


_DEVELOPMENT_SECRET_KEY = "dev"


def create_app(test_config=None):
    """Create an application, optionally overriding configuration for tests."""
    app = Flask(__name__)
    production = os.environ.get("NUTRITION_ENV") == "production"

    # A relative SQLite path is saved in the app's instance/ folder, which git ignores
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", _DEVELOPMENT_SECRET_KEY),
        SQLALCHEMY_DATABASE_URI="sqlite:///nutrition.sqlite",
    )

    if test_config is not None:
        # Tests can pass their own config, e.g. {"TESTING": True}
        app.config.from_mapping(test_config)

    if production:
        secret_key = app.config["SECRET_KEY"]
        if not isinstance(secret_key, str) or secret_key.strip() in (
            "",
            _DEVELOPMENT_SECRET_KEY,
        ):
            raise RuntimeError("Set a non-development SECRET_KEY for production.")
        app.config.update(
            SESSION_COOKIE_SECURE=True,
            SESSION_COOKIE_HTTPONLY=True,
            SESSION_COOKIE_SAMESITE="Lax",
        )

    # Every POST form must send the csrf_token that its page gave it (NUT-56)
    CSRFProtect(app)

    # A missing or expired token (after 1 hour) gets a page that says what to do (NUT-61)
    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return render_template("csrf_error.html"), 400

    db.init_app(app)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_recipes_command)
    app.cli.add_command(seed_ingredients_command)

    login_manager.init_app(app)
    # ``login_required`` redirects unauthenticated requests to this endpoint.
    login_manager.login_view = "auth.login"
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(home_bp)
    app.register_blueprint(cook_bp)
    app.register_blueprint(recipes_bp)
    app.register_blueprint(saved_blueprint)
    app.register_blueprint(inventory_blueprint)
    app.register_blueprint(shopping_blueprint)

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return render_template("405.html"), 405

    @app.errorhandler(500)
    def internal_server_error(error):
        return render_template("500.html"), 500

    # Temporary route so we can check the app starts (home page story replaces this)
    @app.route("/hello")
    def hello():
        return "Hello, Nutrition App!"

    return app
