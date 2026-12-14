"""Tests for the full recipe page (NUT-49)."""

import unittest

from app_flask.nutrition import create_app
from app_flask.nutrition.db import db
from app_flask.nutrition.inventory_service import add_inventory_item
from app_flask.nutrition.models import Recipe, RecipeIngredient, RecipeStep
from app_flask.nutrition.user_service import create_user


class RecipePageTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
            }
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.recipe = Recipe(
            name="Chicken Rice",
            source="test",
            source_id="chicken-rice",
            source_url="",
            image_url="https://example.com/chicken-rice.jpg",
            source_link="https://example.com/chicken-rice",
        )
        self.recipe.ingredients.extend(
            [
                RecipeIngredient(name="Chicken Breast", amount="200 g"),
                RecipeIngredient(name="Rice", amount="1 cup"),
            ]
        )
        self.recipe.steps.extend(
            [
                RecipeStep(step_number=2, text="Add the chicken."),
                RecipeStep(step_number=1, text="Cook the rice."),
            ]
        )
        db.session.add(self.recipe)
        db.session.commit()
        db.session.expire(self.recipe, ["steps"])
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def test_recipe_page_shows_ingredients_and_ordered_steps(self):
        page = self.client.get(f"/recipes/{self.recipe.id}")

        self.assertEqual(page.status_code, 200)
        self.assertIn(b"200 g Chicken", page.data)
        self.assertIn(b"1 cup Rice", page.data)
        self.assertIn(
            b'<img class="recipe-image" src="https://example.com/chicken-rice.jpg" '
            b'alt="Chicken Rice" loading="lazy">',
            page.data,
        )
        self.assertIn(
            b'Source: <a href="https://example.com/chicken-rice">Original recipe</a>',
            page.data,
        )
        self.assertNotIn(b"ingredient-status", page.data)
        self.assertLess(page.data.index(b"Cook the rice."), page.data.index(b"Add the chicken."))

    def test_recipe_from_search_marks_have_and_missing_with_accessible_text(self):
        search = self.client.get("/cook", query_string={"ingredients": "chicken"})
        self.assertIn(
            f'href="/recipes/{self.recipe.id}?ingredients=chicken"'.encode(),
            search.data,
        )

        page = self.client.get(
            f"/recipes/{self.recipe.id}", query_string={"ingredients": ["chicken"]}
        )

        self.assertIn(b'class="ingredient-status have"', page.data)
        self.assertIn(b'<span aria-hidden="true">\xe2\x9c\x93</span>', page.data)
        self.assertIn(b'class="visually-hidden">have</span>', page.data)
        self.assertIn(b'class="ingredient-status missing"', page.data)
        self.assertIn(b'<span aria-hidden="true">\xe2\x9c\x97</span>', page.data)
        self.assertIn(b'class="visually-hidden">missing</span>', page.data)

    def test_recipe_opened_elsewhere_uses_signed_in_users_kitchen(self):
        user = create_user("ana@example.com", "secret123")
        add_inventory_item(user.id, "rice")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )

        page = self.client.get(f"/recipes/{self.recipe.id}")

        self.assertIn(b'class="ingredient-status missing"', page.data)
        self.assertIn(b'class="ingredient-status have"', page.data)

    def test_guest_recipe_page_links_back_to_search(self):
        page = self.client.get(f"/recipes/{self.recipe.id}")

        self.assertIn(b'href="/cook">Back to recipe search</a>', page.data)
        self.assertNotIn(f'action="/saved/{self.recipe.id}"'.encode(), page.data)

    def test_signed_in_user_can_save_from_recipe_page(self):
        create_user("ana@example.com", "secret123")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )
        recipe_url = f"/recipes/{self.recipe.id}"
        save_url = f"/saved/{self.recipe.id}"

        page = self.client.get(recipe_url)
        self.assertIn(f'action="{save_url}"'.encode(), page.data)

        saved = self.client.post(
            save_url,
            headers={"Referer": f"http://localhost{recipe_url}"},
            follow_redirects=True,
        )
        self.assertEqual(saved.request.path, recipe_url)
        self.assertIn(b'<span class="saved">Saved</span>', saved.data)

    def test_missing_recipe_is_not_found(self):
        self.assertEqual(self.client.get("/recipes/999").status_code, 404)

    def test_recipe_without_saved_steps_shows_a_fallback(self):
        recipe = Recipe(
            name="Recipe without instructions",
            source="test",
            source_id="no-steps",
            source_url="",
        )
        db.session.add(recipe)
        db.session.commit()

        page = self.client.get(f"/recipes/{recipe.id}")

        self.assertIn(b"Instructions are not available for this recipe yet.", page.data)

    def test_recipe_without_original_source_links_to_the_mealdb_page(self):
        recipe = Recipe(
            name="Recipe without a source",
            source="TheMealDB",
            source_id="52795",
            source_url="https://www.themealdb.com/api/json/v1/1/lookup.php?i=52795",
            source_link=None,
        )
        db.session.add(recipe)
        db.session.commit()

        page = self.client.get(f"/recipes/{recipe.id}")

        self.assertIn(
            b'Source: <a href="https://www.themealdb.com/meal/52795">TheMealDB</a>',
            page.data,
        )

    def test_cook_results_link_to_recipe_page(self):
        page = self.client.get("/cook", query_string={"ingredients": "rice"})

        self.assertEqual(page.status_code, 200)
        self.assertIn(b'class="recipe-thumbnail"', page.data)
        self.assertIn(
            f'href="/recipes/{self.recipe.id}?ingredients=rice"'.encode(),
            page.data,
        )

    def test_saved_recipes_link_to_recipe_page(self):
        create_user("ana@example.com", "secret123")
        self.client.post(
            "/login",
            data={"email": "ana@example.com", "password": "secret123"},
        )
        self.client.post(f"/saved/{self.recipe.id}")

        page = self.client.get("/saved")

        self.assertIn(b'class="recipe-thumbnail"', page.data)
        self.assertIn(
            f'href="/recipes/{self.recipe.id}"'.encode(),
            page.data,
        )


if __name__ == "__main__":
    unittest.main()
