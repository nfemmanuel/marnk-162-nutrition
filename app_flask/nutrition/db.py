"""The database for the app.

`db` is created here without an app and connected to it in create_app(), so
models can import it without importing the app. `flask --app nutrition init-db`
creates any missing tables and keeps existing data.
"""

import click
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


@click.command("init-db")
def init_db_command():
    """Create missing tables and add recipe metadata columns to older databases."""
    db.create_all()
    upgrade_recipe_metadata()
    click.echo("Created the database tables.")


def upgrade_recipe_metadata():
    """Add nullable photo/source columns to a recipes table created by an older app."""
    if not db.inspect(db.engine).has_table("recipes"):
        return
    columns = {
        column["name"] for column in db.inspect(db.engine).get_columns("recipes")
    }
    with db.engine.begin() as connection:
        if "image_url" not in columns:
            connection.exec_driver_sql(
                "ALTER TABLE recipes ADD COLUMN image_url VARCHAR(500)"
            )
        if "source_link" not in columns:
            connection.exec_driver_sql(
                "ALTER TABLE recipes ADD COLUMN source_link VARCHAR(500)"
            )
