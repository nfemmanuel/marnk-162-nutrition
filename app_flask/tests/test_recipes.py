"""Offline recipe API-validation, CLI and database tests."""

import unittest
from unittest.mock import patch

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.models import Recipe, RecipeIngredient
from app_flask.nutrition.recipe_api import download_recipes, validate_meal


def sample_meal(number, name=None):
    return {
        "idMeal": str(number), "strMeal": name or f"Recipe {number}",
        "strMealThumb": f"https://www.themealdb.com/images/meals/{number}.jpg",
        "strSource": f"https://example.com/recipes/{number}",
        "strIngredient1": "Rice", "strMeasure1": "1 cup",
        "strIngredient2": "Water", "strMeasure2": "2 cups",
        "strInstructions": "Cook the rice.\r\n\r\nServe it.",
    }


class APIValidationTest(unittest.TestCase):
    def test_valid_record(self):
        """A valid API record is normalized with source metadata."""
        record = validate_meal(sample_meal(52795, "Chicken Handi"))
        self.assertEqual(record["source_id"], "52795")
        self.assertEqual(record["ingredients"][0]["amount"], "1 cup")
        self.assertEqual(record["instructions"], ["Cook the rice.", "Serve it."])
        self.assertEqual(record["source"], "TheMealDB")
        self.assertIn("lookup.php?i=52795", record["source_url"])
        self.assertEqual(
            record["image_url"], "https://www.themealdb.com/images/meals/52795.jpg"
        )
        self.assertEqual(record["source_link"], "https://example.com/recipes/52795")

    def test_invalid_or_missing_optional_source_urls_are_none(self):
        meal = sample_meal(1)
        meal["strMealThumb"] = "javascript:alert(1)"
        meal["strSource"] = ""

        record = validate_meal(meal)

        self.assertIsNone(record["image_url"])
        self.assertIsNone(record["source_link"])

    def test_instruction_steps_preserve_order_and_drop_blank_lines(self):
        """Instruction text keeps its order and excludes blank lines."""
        meal = sample_meal(1)
        meal["strInstructions"] = "First step.\n\nSecond step.\n\n"

        record = validate_meal(meal)

        self.assertEqual(record["instructions"], ["First step.", "Second step."])

    def test_instruction_headings_and_numbering_are_removed(self):
        """Step labels are removed without changing decimal quantities."""
        meal = sample_meal(1)
        meal["strInstructions"] = (
            "STEP 1\n"
            "1. STEP 1\n"
            "1. 1. Clean and cut the vegetables.\n"
            "2\n"
            "Add 1.5 cups flour."
        )

        record = validate_meal(meal)

        self.assertEqual(
            record["instructions"],
            ["Clean and cut the vegetables.", "Add 1.5 cups flour."],
        )

    def test_missing_instructions_are_an_empty_list(self):
        """A record without instructions normalizes to an empty list."""
        meal = sample_meal(1)
        meal.pop("strInstructions")

        self.assertEqual(validate_meal(meal)["instructions"], [])

    def test_missing_amount_is_rejected(self):
        """An ingredient without an amount invalidates the record."""
        item = sample_meal(1)
        item["strMeasure2"] = ""
        self.assertIsNone(validate_meal(item))

    def test_orphan_amount_is_rejected(self):
        """An amount without an ingredient invalidates the record."""
        item = sample_meal(1)
        item["strMeasure3"] = "2 tsp"
        self.assertIsNone(validate_meal(item))

    def test_duplicates_and_invalid_records_excluded(self):
        """Downloading excludes duplicate and invalid API records."""
        def fake_fetch(term):
            if term == "chicken":
                return [{"idMeal": "bad"}, sample_meal(1), sample_meal(1)] + [
                    sample_meal(i) for i in range(2, 31)
                ]
            return [sample_meal(i) for i in range(31, 41)]

        records, rejected = download_recipes(40, fake_fetch)
        self.assertEqual(len(records), 40)
        self.assertEqual(rejected, 1)
        self.assertEqual(len({r["source_id"] for r in records}), 40)

    def test_round_robin_includes_later_search_terms(self):
        """Downloading rotates across search terms before taking more results."""
        from app_flask.nutrition.recipe_api import SEARCH_TERMS

        def fake_fetch(term):
            number = SEARCH_TERMS.index(term)
            return [
                sample_meal(1000 + number * 3 + i, f"{term} {i}")
                for i in range(3)
            ]

        records, rejected = download_recipes(40, fake_fetch)
        self.assertEqual(rejected, 0)
        self.assertEqual(
            [recipe["name"] for recipe in records[:len(SEARCH_TERMS)]],
            [f"{term} 0" for term in SEARCH_TERMS],
        )
        self.assertEqual(records[len(SEARCH_TERMS)]["name"], "chicken 1")

    def test_insufficient_records_is_error(self):
        """Downloading fewer valid recipes than requested raises an error."""
        with self.assertRaises(ValueError):
            download_recipes(40, lambda term: [])


class RecipeSeedTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_import_and_repeat_are_idempotent(self):
        """Repeated seeding does not duplicate recipes or their steps."""
        entries = [validate_meal(sample_meal(i)) for i in range(1, 41)]
        with patch("app_flask.nutrition.seed.download_recipes", return_value=(entries, 2)):
            runner = self.app.test_cli_runner()
            first = runner.invoke(args=["seed-recipes"])
            self.assertEqual(first.exit_code, 0, first.output)
            recipe = db.session.query(Recipe).filter_by(source_id="1").one()
            self.assertEqual(
                recipe.image_url, "https://www.themealdb.com/images/meals/1.jpg"
            )
            self.assertEqual(recipe.source_link, "https://example.com/recipes/1")
            second = runner.invoke(args=["seed-recipes"])
        self.assertEqual(first.exit_code, 0, first.output)
        self.assertIn("added 40", first.output)
        self.assertEqual(second.exit_code, 0, second.output)
        self.assertIn("added 0", second.output)
        self.assertEqual(db.session.query(Recipe).count(), 40)
        self.assertEqual(db.session.query(RecipeIngredient).count(), 80)
        recipe = db.session.query(Recipe).filter_by(source_id="1").one()
        self.assertEqual(
            [step.text for step in recipe.steps],
            ["Cook the rice.", "Serve it."],
        )

    def test_seed_adds_steps_to_an_existing_recipe(self):
        """Seeding fills missing steps and refreshes source metadata."""
        recipe = Recipe(
            name="Recipe 1",
            source="TheMealDB",
            source_id="1",
            source_url="",
        )
        recipe.ingredients.extend(
            [
                RecipeIngredient(name="Rice", amount="1 cup"),
                RecipeIngredient(name="Water", amount="2 cups"),
            ]
        )
        db.session.add(recipe)
        db.session.commit()
        entries = [validate_meal(sample_meal(i)) for i in range(1, 41)]

        with patch("app_flask.nutrition.seed.download_recipes", return_value=(entries, 0)):
            result = self.app.test_cli_runner().invoke(args=["seed-recipes"])

        self.assertEqual(result.exit_code, 0, result.output)
        stored = db.session.query(Recipe).filter_by(source_id="1").one()
        self.assertEqual(
            [step.text for step in stored.steps],
            ["Cook the rice.", "Serve it."],
        )
        self.assertEqual(
            stored.image_url, "https://www.themealdb.com/images/meals/1.jpg"
        )
        self.assertEqual(stored.source_link, "https://example.com/recipes/1")

    def test_init_db_adds_metadata_columns_to_an_existing_recipe_table(self):
        """init-db upgrades an older recipes table without losing its rows."""
        db.drop_all()
        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE recipes ("
                "id INTEGER PRIMARY KEY, name VARCHAR(120) NOT NULL, "
                "source VARCHAR(40) NOT NULL, source_id VARCHAR(40) NOT NULL, "
                "source_url VARCHAR(255) NOT NULL, "
                "UNIQUE (source, source_id))"
            )
            connection.exec_driver_sql(
                "INSERT INTO recipes (id, name, source, source_id, source_url) "
                "VALUES (1, 'Old recipe', 'TheMealDB', '1', 'lookup')"
            )

        result = self.app.test_cli_runner().invoke(args=["init-db"])

        self.assertEqual(result.exit_code, 0, result.output)
        columns = {
            column["name"] for column in db.inspect(db.engine).get_columns("recipes")
        }
        inventory_columns = {
            column["name"]
            for column in db.inspect(db.engine).get_columns("inventory_items")
        }
        stored = db.session.get(Recipe, 1)
        self.assertIn("image_url", columns)
        self.assertIn("source_link", columns)
        self.assertIn("quantity", inventory_columns)
        self.assertIn("unit", inventory_columns)
        self.assertEqual(stored.name, "Old recipe")

    def test_download_failure_does_not_change_tables(self):
        """A failed download leaves the recipe tables unchanged."""
        with patch("app_flask.nutrition.seed.download_recipes", side_effect=ValueError("offline")):
            result = self.app.test_cli_runner().invoke(args=["seed-recipes"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(db.session.query(Recipe).count(), 0)


class CommandContextTest(unittest.TestCase):
    def test_seed_cli_runs_without_manual_app_context(self):
        """The seed command creates its own application context."""
        app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
        records = [validate_meal(sample_meal(i)) for i in range(1, 31)]
        with patch("app_flask.nutrition.seed.download_recipes", return_value=(records, 0)):
            result = app.test_cli_runner().invoke(args=["seed-recipes", "--count", "30"])
        self.assertEqual(result.exit_code, 0, result.output)
        with app.app_context():
            self.assertEqual(db.session.query(Recipe).count(), 30)
            db.session.remove()
            db.drop_all()


if __name__ == "__main__":
    unittest.main()
