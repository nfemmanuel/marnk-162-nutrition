"""The database for the app.

`db` is created here without an app and connected to it in create_app(), so
models can import it without importing the app. `flask --app nutrition init-db`
creates any missing tables and columns while keeping existing data.
"""

import click
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Columns added to tables that already exist in a deployed database.
# create_all() only makes new tables, so init-db and seed-recipes add these
# columns with ALTER TABLE.
NEW_COLUMNS = {
    "inventory_items": {"quantity": "FLOAT", "unit": "VARCHAR(10)"},  # NUT-73
    "ingredients": {"category": "VARCHAR(40)"},  # Ingredient picker categories
    "recipes": {
        "image_url": "VARCHAR(500)",
        "source_link": "VARCHAR(500)",
    },  # NUT-72
}


def add_missing_columns():
    """Add every column in NEW_COLUMNS that its table doesn't have yet.

    Return the added columns as "table.column" strings. Old rows get NULL,
    which means "no amount" or no recipe photo/source link.
    """
    added = []
    for table, columns in NEW_COLUMNS.items():
        rows = db.session.execute(db.text(f"PRAGMA table_info({table})"))
        existing = {row.name for row in rows}
        for column, column_type in columns.items():
            if column not in existing:
                db.session.execute(
                    db.text(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")
                )
                added.append(f"{table}.{column}")
    db.session.commit()
    return added


@click.command("init-db")
def init_db_command():
    """Create missing tables and columns."""
    db.create_all()
    added = add_missing_columns()
    click.echo("Created the database tables.")
    if added:
        click.echo("Added columns: " + ", ".join(added))
