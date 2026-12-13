"""Tests for matching recipes to the user's ingredients (NUT-34, NUT-36).

Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.matching import match_recipes
from app_flask.nutrition.models import Food, Ingredient, Recipe, RecipeIngredient


def add_recipe(name, ingredients):
    """Store a recipe with these ingredient names."""
    recipe = Recipe(name=name, source="test", source_id=name, source_url="")
    for ingredient in ingredients:
        recipe.ingredients.append(RecipeIngredient(name=ingredient, amount="1"))
    db.session.add(recipe)
    db.session.commit()


class MatchRecipesTest(unittest.TestCase):
    """match_recipes() against a small set of recipes."""

    def setUp(self):
        """Make a test app with an in-memory database and three recipes."""
        self.app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        add_recipe("Omelette", ["Eggs", "Butter"])
        add_recipe("Pancakes", ["Eggs", "Milk", "Flour"])
        add_recipe("Lasagne", ["Pasta", "Beef", "Tomato", "Cheese"])
        add_recipe("Chicken Curry", ["Chicken Breast", "Eggplant", "Curry Paste", "Coconut Milk"])
        add_recipe("Stuffed Peppers", ["Red Pepper", "Rice", "Salt", "Olive Oil", "Water"])

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # Closes the SQLite connection the pool keeps open
        self.context.pop()

    def names(self, results):
        """Return the recipe names in the results, in order."""
        return [result["recipe"].name for result in results]

    def test_exact_match_has_nothing_missing(self):
        """A recipe the user has everything for comes back with an empty missing list."""
        results = match_recipes(["Eggs", "Butter"])

        self.assertEqual(results[0]["recipe"].name, "Omelette")
        self.assertEqual(results[0]["missing"], [])

    def test_names_what_is_missing(self):
        """A recipe one or two ingredients short lists those ingredients."""
        results = match_recipes(["Eggs"])

        missing = {r["recipe"].name: r["missing"] for r in results}
        self.assertEqual(missing["Omelette"], ["butter"])
        self.assertEqual(missing["Pancakes"], ["flour", "milk"])

    def test_more_than_two_missing_is_still_returned(self):
        """A recipe with more than two missing ingredients remains a useful match."""
        results = match_recipes(["Pasta"])

        lasagne = next(result for result in results if result["recipe"].name == "Lasagne")
        self.assertEqual(lasagne["missing"], ["beef", "cheese", "tomato"])

    def test_ordinary_ingredient_list_shows_closest_recipes(self):
        """An ordinary list shows partial matches and the ingredients still needed."""
        results = match_recipes(["chicken", "onion", "rice"])

        chicken_curry = next(
            result for result in results if result["recipe"].name == "Chicken Curry"
        )
        self.assertEqual(chicken_curry["missing"], ["coconut milk", "curry paste", "eggplant"])

    def test_only_the_five_closest_recipes_are_returned(self):
        """More than five exact matches are capped and ordered by name."""
        for number in range(6):
            add_recipe(
                f"Chicken Rice {number}",
                ["Chicken", "Onion", "Rice"],
            )

        results = match_recipes(["chicken", "onion", "rice"])

        self.assertEqual(
            self.names(results),
            [f"Chicken Rice {number}" for number in range(5)],
        )

    def test_fewest_missing_comes_first(self):
        """Recipes are ordered by how many ingredients they still need."""
        self.assertEqual(
            self.names(match_recipes(["Eggs", "Butter", "Milk"]))[:2],
            ["Omelette", "Pancakes"],
        )

    def test_tie_goes_to_the_recipe_using_more_of_what_i_have(self):
        """With the same number missing, the recipe using more of my ingredients comes first."""
        self.assertEqual(
            self.names(match_recipes(["Eggs", "Milk"]))[:2],
            ["Pancakes", "Omelette"],
        )

    def test_full_tie_goes_in_alphabetical_order(self):
        """Same number missing and used: alphabetical, whatever order they were stored in."""
        add_recipe("Zucchini Toast", ["Bread", "Zucchini"])
        add_recipe("Apple Toast", ["Bread", "Apple"])

        results = self.names(match_recipes(["Bread"]))

        self.assertEqual(results[:2], ["Apple Toast", "Zucchini Toast"])

    def test_ignores_case_and_spaces(self):
        """'  eggs ' matches 'Eggs'."""
        results = match_recipes(["  eggs ", "BUTTER"])

        self.assertEqual(results[0]["missing"], [])

    def test_no_ingredients_gives_no_recipes(self):
        """An empty list, or only blank names, returns nothing."""
        self.assertEqual(match_recipes([]), [])
        self.assertEqual(match_recipes(["  "]), [])

    def test_staples_are_never_missing(self):
        """Salt, oil and water count as owned without being typed."""
        results = match_recipes(["Red Pepper", "Rice"])

        self.assertEqual(results[0]["recipe"].name, "Stuffed Peppers")
        self.assertEqual(results[0]["missing"], [])

    def test_staples_are_exact_names(self):
        """The staple "pepper" doesn't cover "red pepper"."""
        results = match_recipes(["Rice"])

        self.assertEqual(results[0]["missing"], ["red pepper"])

    def test_recipe_using_nothing_i_have_is_left_out(self):
        """A recipe that is only staples plus things I don't have isn't returned."""
        self.assertNotIn("Stuffed Peppers", self.names(match_recipes(["Eggs"])))

    def test_typing_only_a_staple_matches_nothing(self):
        """A pantry of just "salt" doesn't match the recipes that use salt."""
        self.assertEqual(match_recipes(["Salt"]), [])

    def test_partial_name_matches_whole_words(self):
        """"chicken" covers "Chicken Breast", and "curry paste" still matches itself."""
        results = match_recipes(["chicken", "curry paste"])

        self.assertEqual(results[0]["recipe"].name, "Chicken Curry")
        self.assertEqual(results[0]["missing"], ["coconut milk", "eggplant"])

    def test_partial_name_needs_a_whole_word(self):
        """"egg" doesn't cover "Eggplant"."""
        results = match_recipes(["chicken", "curry paste", "coconut milk", "egg"])

        self.assertEqual(results[0]["recipe"].name, "Chicken Curry")
        self.assertEqual(results[0]["missing"], ["eggplant"])

    def test_eggs_leave_eggplant_missing(self):
        """Eggs cannot supply eggplant, including the seed data's spaced spelling."""
        add_recipe("Eggplant Adobo", ["Egg Plants", "Flour"])
        add_recipe("Roasted Eggplant", ["Eggplant", "Flour"])

        for egg in ("egg", "eggs"):
            with self.subTest(ingredient=egg):
                results = match_recipes([egg, "flour"])
                missing = {result["recipe"].name: result["missing"] for result in results}
                self.assertEqual(missing["Eggplant Adobo"], ["egg plants"])
                self.assertEqual(missing["Roasted Eggplant"], ["eggplant"])
                self.assertEqual(results[0]["recipe"].name, "Pancakes")

    def test_eggplant_covers_spaced_spelling(self):
        """Eggplant covers the same ingredient when a recipe spells it 'egg plants'."""
        add_recipe("Eggplant Adobo", ["Egg Plants"])

        results = match_recipes(["eggplant"])

        self.assertEqual(results[0]["recipe"].name, "Eggplant Adobo")
        self.assertEqual(results[0]["missing"], [])

    def test_longer_name_does_not_cover_a_shorter_one(self):
        """Having "egg yolks" doesn't count as having "Eggs"."""
        self.assertEqual(match_recipes(["egg yolks"]), [])

    def test_two_names_for_the_same_food_match(self):
        """"egg" covers "Eggs" when the ingredients table gives both the same food."""
        db.session.add(Food(fdc_id=1, description="Egg", calories=0, protein=0, carbs=0, fat=0))
        db.session.add(Ingredient(name="egg", fdc_id=1))
        db.session.add(Ingredient(name="eggs", fdc_id=1))
        db.session.commit()

        results = match_recipes(["egg", "butter"])

        self.assertEqual(results[0]["recipe"].name, "Omelette")
        self.assertEqual(results[0]["missing"], [])

    def test_singular_covers_plural(self):
        """"carrot" covers "Carrots"."""
        add_recipe("Carrot Soup", ["Carrots", "Salt"])

        results = match_recipes(["carrot"])

        self.assertEqual(results[0]["recipe"].name, "Carrot Soup")
        self.assertEqual(results[0]["missing"], [])

    def test_plural_covers_singular(self):
        """"potatoes" covers "Potato"."""
        add_recipe("Baked Potato", ["Potato", "Salt"])

        results = match_recipes(["potatoes"])

        self.assertEqual(results[0]["recipe"].name, "Baked Potato")
        self.assertEqual(results[0]["missing"], [])

    def test_y_and_ies_match(self):
        """"berry" covers "Berries"."""
        add_recipe("Berry Bowl", ["Berries", "Salt"])

        results = match_recipes(["berry"])

        self.assertEqual(results[0]["recipe"].name, "Berry Bowl")
        self.assertEqual(results[0]["missing"], [])

    def test_singular_still_needs_a_whole_word(self):
        """"egg" still doesn't cover "Eggplant"."""
        add_recipe("Grilled Eggplant", ["Eggplant", "Salt"])

        self.assertNotIn("Grilled Eggplant", self.names(match_recipes(["egg"])))

    def test_names_ending_in_ss_are_kept(self):
        """"swiss cheese" still matches "Swiss Cheese"."""
        add_recipe("Cheese Toast", ["Swiss Cheese", "Salt"])

        results = match_recipes(["swiss cheese"])

        self.assertEqual(results[0]["recipe"].name, "Cheese Toast")
        self.assertEqual(results[0]["missing"], [])

    def add_spices(self):
        """Store cumin and paprika as spices (no USDA food) and a recipe that uses them."""
        db.session.add(Ingredient(name="cumin", fdc_id=None))
        db.session.add(Ingredient(name="paprika", fdc_id=None))
        db.session.commit()
        add_recipe("Spiced Rice", ["Rice", "Cumin", "Paprika"])

    def test_spices_are_never_missing(self):
        """Spices are a taste choice, so a recipe isn't missing them (Nov 17 standup)."""
        self.add_spices()

        results = match_recipes(["rice"])

        self.assertEqual(results[0]["recipe"].name, "Spiced Rice")
        self.assertEqual(results[0]["missing"], [])

    def test_typing_only_a_spice_matches_nothing(self):
        """Spices don't count as used either, like staples."""
        self.add_spices()

        self.assertNotIn("Spiced Rice", self.names(match_recipes(["cumin"])))


if __name__ == "__main__":
    unittest.main()
