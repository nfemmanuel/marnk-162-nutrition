"""Tests for the to-buy list (NUT-74).

Each test uses an in-memory database and Flask's test client, so it goes
through the real routes. Ana is logged in; Ben is a second user. The recipe
needs 1.2 kg chicken, 1 cup rice, 2 tbs onion and salt; salt is a staple,
so it is never missing.
Run from the repo root:  python -m unittest discover -s app_flask/tests -t .
"""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item, list_inventory_items
from app_flask.nutrition.models import InventoryItem, Recipe, RecipeIngredient, ShoppingItem
from app_flask.nutrition.shopping_service import (
    add_shopping_items,
    amount_from_recipe,
    list_shopping_items,
)
from app_flask.nutrition.user_service import create_user, delete_user


class AmountFromRecipeTest(unittest.TestCase):
    """amount_from_recipe() reads recipe amounts that fit My Kitchen's units."""

    def test_amounts_in_kitchen_units(self):
        """Weights, volumes, cups and plain counts are read, even "100g" and "1 ½"."""
        examples = {
            "100g": (100, "g"),
            "0.001 kg": (0.001, "kg"),
            "1.2 kg": (1.2, "kg"),
            "1 L": (1, "l"),
            "3 Cups": (3, "cups"),
            "¼ cup": (0.25, "cups"),
            "1 1/2": (1.5, "pcs"),
            "1 ½": (1.5, "pcs"),
            "2": (2, "pcs"),
            "1 chopped": (1, "pcs"),
        }
        for text, amount in examples.items():
            with self.subTest(text=text):
                self.assertEqual(amount_from_recipe(text), amount)

    def test_other_amounts_are_left_empty(self):
        """Spoons, cloves, words and nonsense give no amount rather than a wrong one."""
        for text in ["2 tbs", "3 cloves", "5 chopped cloves", "Pinch", "To taste", "", "0", "1/0", "inf"]:
            with self.subTest(text=text):
                self.assertEqual(amount_from_recipe(text), (None, None))


class ToBuyTest(unittest.TestCase):
    """Adding a recipe's missing ingredients, and the /to-buy page."""

    def setUp(self):
        """Make a test app with one recipe, two users, and log Ana in."""
        self.app = create_app(
            {"TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False}
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        recipe = Recipe(name="Chicken Rice", source="test", source_id="chicken-rice", source_url="")
        recipe.ingredients.extend(
            RecipeIngredient(name=name, amount=amount)
            for name, amount in [("Chicken", "1.2 kg"), ("Rice", "1 cup"), ("Onion", "2 tbs"), ("Salt", "To taste")]
        )
        db.session.add(recipe)
        db.session.commit()
        self.recipe_url = f"/recipes/{recipe.id}"
        self.add_url = f"/to-buy/recipe/{recipe.id}"
        self.ana = create_user("ana@example.com", "secret123").id
        self.ben = create_user("ben@example.com", "secret123").id
        self.client = self.app.test_client()
        self.client.post("/login", data={"email": "ana@example.com", "password": "secret123"})

    def tearDown(self):
        """Throw the test database away."""
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def shopping_item(self, name, user_id=None):
        """Return one stored to-buy item (Ana's by default), read fresh from the database."""
        db.session.expire_all()
        return db.session.get(ShoppingItem, (user_id or self.ana, name))

    def test_recipe_page_shows_what_is_missing(self):
        """With rice at home, the button lists chicken and onion, not salt."""
        add_inventory_item(self.ana, "rice")

        page = self.client.get(self.recipe_url).get_data(as_text=True)

        self.assertIn("Missing from your kitchen: chicken, onion", page)
        self.assertIn(f'action="{self.add_url}"', page)

    def test_direct_visit_with_empty_kitchen_shows_to_buy_without_marks(self):
        page = self.client.get(self.recipe_url).get_data(as_text=True)

        self.assertNotIn("ingredient-status", page)
        self.assertIn("Missing from your kitchen: chicken, onion, rice", page)
        self.assertIn(f'action="{self.add_url}"', page)

    def test_search_marks_do_not_change_what_the_kitchen_needs(self):
        """The search covers chicken, but the saved kitchen is empty."""
        page = self.client.get(
            self.recipe_url, query_string={"ingredients": "chicken"}
        ).get_data(as_text=True)

        self.assertEqual(page.count('class="ingredient-status missing"'), 2)
        self.assertIn("Missing from your kitchen: chicken, onion, rice", page)
        self.assertIn(f'action="{self.add_url}"', page)
        self.client.post(self.add_url)
        self.assertEqual(list_shopping_items(self.ana), ["chicken", "onion", "rice"])

    def test_add_missing_puts_them_on_the_list(self):
        """One click adds every missing ingredient and goes back to the recipe."""
        add_inventory_item(self.ana, "rice")

        response = self.client.post(self.add_url)

        self.assertEqual(response.headers["Location"], self.recipe_url)
        self.assertEqual(list_shopping_items(self.ana), ["chicken", "onion"])

    def test_repeated_ingredients_are_totalled_only_once(self):
        """Combine recipe lines, even across units, without doubling on a second click."""
        recipe = db.session.execute(db.select(Recipe)).scalar_one()
        recipe.ingredients.extend([
            RecipeIngredient(name=" chicken ", amount="300 g"),
            RecipeIngredient(name="CHICKEN", amount="0.501 kg"),
            RecipeIngredient(name="Rice", amount="1/2 cup"),
            RecipeIngredient(name="Onion", amount="1"),
            RecipeIngredient(name="Milk", amount="⅓ cup"),
            RecipeIngredient(name="Milk", amount="⅔ cup"),
        ])
        db.session.commit()

        self.client.post(self.add_url)
        self.client.post(self.add_url)

        self.assertEqual(self.shopping_item("milk").amount(), "1 cup")
        self.assertEqual(self.shopping_item("chicken").amount(), "2.001 kg")
        self.assertEqual(self.shopping_item("rice").amount(), "1.5 cups")
        self.assertEqual(self.shopping_item("onion").amount(), "")

    def test_added_items_get_the_recipes_amounts(self):
        """Chicken and rice get their recipe amounts; "2 tbs" onion gets none."""
        self.client.post(self.add_url)

        page = self.client.get("/to-buy").get_data(as_text=True)
        self.assertIn('chicken · <span class="amount">1.2 kg</span>', page)
        self.assertIn('rice · <span class="amount">1 cup</span>', page)
        self.assertIsNone(self.shopping_item("onion").quantity)

    def test_adding_twice_does_not_duplicate(self):
        """A second click, or a name already on the list, adds nothing new."""
        add_shopping_items(self.ana, ["onion"])

        self.client.post(self.add_url)
        page = self.client.post(self.add_url, follow_redirects=True)

        self.assertIn(b"already on your to-buy list", page.data)
        self.assertEqual(list_shopping_items(self.ana), ["chicken", "onion", "rice"])

    def test_nothing_missing(self):
        """With everything at home, there is no button and nothing is added."""
        for name in ["chicken", "rice", "onion"]:
            add_inventory_item(self.ana, name)

        page = self.client.get(self.recipe_url)
        self.assertIn(b"You have everything for this recipe.", page.data)

        self.client.post(self.add_url)
        self.assertEqual(list_shopping_items(self.ana), [])

    def test_unknown_recipe_is_not_found(self):
        """Adding from a recipe that doesn't exist gives 404."""
        self.assertEqual(self.client.post("/to-buy/recipe/999").status_code, 404)

    def test_page_lists_items(self):
        """The nav links to /to-buy, which lists my items from A to Z."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        page = self.client.get("/to-buy").get_data(as_text=True)

        self.assertIn('href="/to-buy">To buy</a>', page)
        self.assertLess(page.index("chicken"), page.index("rice"))

    def test_edit_amount(self):
        """The edit form changes an item's amount, refuses bad input, and clears it."""
        add_shopping_items(self.ana, ["rice"])

        page = self.client.post(
            "/to-buy/amount", data={"name": "rice", "quantity": "1", "unit": "cups"}, follow_redirects=True
        )
        self.assertIn(b"rice: 1 cup.", page.data)

        self.client.post("/to-buy/amount", data={"name": "rice", "quantity": "2", "unit": "kg"})
        self.assertEqual(self.shopping_item("rice").amount(), "2 kg")

        page = self.client.post(
            "/to-buy/amount", data={"name": "rice", "quantity": "-1", "unit": "kg"}, follow_redirects=True
        )
        self.assertIn(b"more than 0", page.data)
        self.assertEqual(self.shopping_item("rice").amount(), "2 kg")

        self.client.post("/to-buy/amount", data={"name": "rice", "quantity": "", "unit": "kg"})
        self.assertEqual(self.shopping_item("rice").amount(), "")

    def test_cannot_edit_another_users_amount(self):
        """Ana's edit form never changes Ben's list."""
        add_shopping_items(self.ben, ["rice"], {"rice": (1, "kg")})

        page = self.client.post(
            "/to-buy/amount", data={"name": "rice", "quantity": "9", "unit": "kg"}, follow_redirects=True
        )

        self.assertIn(b"not on your to-buy list", page.data)
        self.assertEqual(self.shopping_item("rice", self.ben).amount(), "1 kg")

    def test_remove(self):
        """Remove takes an item off the list without adding it to the kitchen."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        self.client.post("/to-buy/remove", data={"name": "rice"})

        self.assertEqual(list_shopping_items(self.ana), ["chicken"])
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_bought_moves_item_into_kitchen(self):
        """Bought takes the item off the list and puts it in My Kitchen."""
        add_shopping_items(self.ana, ["rice", "chicken"])

        page = self.client.post("/to-buy/bought", data={"name": "rice"}, follow_redirects=True)

        self.assertIn(b"rice is in your kitchen now.", page.data)
        self.assertEqual(list_shopping_items(self.ana), ["chicken"])
        self.assertEqual(list_inventory_items(self.ana), ["rice"])

    def test_bought_takes_its_amount_into_the_kitchen(self):
        """A bought item arrives in My Kitchen with the amount from the list."""
        add_shopping_items(self.ana, ["chicken"], {"chicken": (1.2, "kg")})

        self.client.post("/to-buy/bought", data={"name": "chicken"})

        self.assertIn('chicken · <span class="amount">1.2 kg</span>', self.client.get("/inventory").get_data(as_text=True))

    def test_bought_combines_compatible_amounts_in_the_kitchen_unit(self):
        """Weights, volumes and counts can each be added within their own group."""
        cases = [
            ("eggs", 6, "pcs", 6, "pcs", 12),
            ("milk", 1, "l", 500, "ml", 1.5),
            ("stock", 250, "ml", 0.5, "l", 750),
            ("rice", 0.1, "kg", 200, "g", 0.3),
            ("flour", 250, "g", 1.5, "kg", 1750),
            ("juice", 1, "cups", 120, "ml", 1.5),
            ("cream", 0.5, "l", 2, "cups", 0.98),
            ("beans", 1, "kg", 2, "cups", 1),
            ("apples", 3, "pcs", 500, "g", 3),
        ]
        for name, quantity, unit, bought, bought_unit, expected in cases:
            with self.subTest(name=name):
                add_inventory_item(self.ana, name, quantity, unit)
                add_shopping_items(self.ana, [name], {name: (bought, bought_unit)})

                self.client.post("/to-buy/bought", data={"name": name})

                self.assertIsNone(self.shopping_item(name))
                item = db.session.get(InventoryItem, (self.ana, name))
                self.assertEqual((item.quantity, item.unit), (expected, unit))

    def test_bought_keeps_an_existing_kitchen_item(self):
        """Buying something already in the kitchen keeps its amount and only clears the list."""
        add_inventory_item(self.ana, "rice", 1, "kg")
        add_shopping_items(self.ana, ["rice"])

        self.client.post("/to-buy/bought", data={"name": "rice"})

        self.assertEqual(list_shopping_items(self.ana), [])
        self.assertIn(b"rice \xc2\xb7 <span class=\"amount\">1 kg</span>", self.client.get("/inventory").data)

    def test_lists_are_private(self):
        """Ana never sees Ben's list, and her buttons never change it."""
        add_shopping_items(self.ben, ["saffron", "rice"])

        self.assertNotIn(b"saffron", self.client.get("/to-buy").data)
        self.client.post("/to-buy/remove", data={"name": "rice"})
        self.client.post("/to-buy/bought", data={"name": "saffron"})

        self.assertEqual(list_shopping_items(self.ben), ["rice", "saffron"])
        self.assertEqual(list_inventory_items(self.ana), [])

    def test_signed_out_visitor_is_asked_to_log_in(self):
        """A guest sees a login prompt on the recipe, and the list pages need login."""
        self.client.post("/logout")

        page = self.client.get(self.recipe_url).get_data(as_text=True)
        self.assertIn("to put what you're missing on a to-buy list", page)
        self.assertNotIn(f'action="{self.add_url}"', page)

        for response in [self.client.get("/to-buy"), self.client.post(self.add_url)]:
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.headers["Location"].startswith("/login"))
        self.assertEqual(list_shopping_items(self.ana), [])

    def test_buttons_are_post_only(self):
        """Opening the change addresses as links changes nothing."""
        add_shopping_items(self.ana, ["rice"])

        self.assertEqual(self.client.get(self.add_url).status_code, 405)
        self.assertEqual(self.client.get("/to-buy/bought?name=rice").status_code, 405)
        self.assertEqual(list_shopping_items(self.ana), ["rice"])

    def test_deleting_an_account_deletes_its_list(self):
        """delete_user() removes Ana's list and leaves Ben's alone."""
        add_shopping_items(self.ana, ["rice"])
        add_shopping_items(self.ben, ["rice"])

        self.assertTrue(delete_user(self.ana))

        self.assertEqual(list_shopping_items(self.ana), [])
        self.assertEqual(list_shopping_items(self.ben), ["rice"])


if __name__ == "__main__":
    unittest.main()
