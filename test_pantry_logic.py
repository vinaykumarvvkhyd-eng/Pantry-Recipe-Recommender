"""Unit tests for Pantry Recipe Recommender core modules."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from auth import authenticate_user, register_user
from gemini_helper import (DEFAULT_GEMINI_MODEL, FALLBACK_GEMINI_MODELS, _friendly_api_error, _is_transient_error, clean_api_key, resolve_gemini_api_key, verify_gemini_api_key)
from mealdb_client import (
    IngredientItem, Recipe, is_beef_related, recipe_contains_beef,
    parse_meal_payload, split_instruction_steps, search_recipes_by_pantry, recipe_diet_type,
)
from pantry_logic import (
    build_combined_shopping_list,
    ingredients_match,
    normalize_ingredient,
    parse_pantry_input,
    rank_recipes,
    evaluate_recipe_against_pantry,
    identify_main_ingredients,
)
from storage import add_favourite, assign_meal_plan_slot, load_state, remove_favourite, user_storage_path


class PantryLogicTests(unittest.TestCase):
    """Tests for ingredient normalization, ranking, shopping list, and storage."""

    def test_normalization_and_matching(self) -> None:
        self.assertEqual(normalize_ingredient("Cherry Tomatoes (halved)"), "cherry tomato")
        self.assertTrue(ingredients_match("tomato", "cherry tomatoes"))
        self.assertTrue(ingredients_match("eggs", "Egg"))
        self.assertTrue(ingredients_match("butter", "Unsalted Butter"))
        self.assertTrue(ingredients_match("pasta", "Spaghetti"))
        self.assertTrue(ingredients_match("chicken", "Chicken Breast"))
        self.assertTrue(ingredients_match("fish", "Salmon"))
        self.assertTrue(ingredients_match("noodles", "Egg Noodles"))
        self.assertTrue(ingredients_match("cilantro", "Fresh Coriander"))
        self.assertTrue(ingredients_match("zucchini", "Courgette"))
        # Prevent unrelated derivative/compound ingredient false positives.
        self.assertFalse(ingredients_match("garlic powder", "Garlic"))
        self.assertFalse(ingredients_match("Garlic", "Garlic Powder"))
        self.assertFalse(ingredients_match("peanut butter", "Butter"))
        self.assertFalse(ingredients_match("Butter", "Peanut Butter"))
        self.assertFalse(ingredients_match("Rice", "Rice Vinegar"))
        self.assertFalse(ingredients_match("Rice", "Rice Stick Noodles"))
        self.assertFalse(ingredients_match("Chicken", "Chicken Stock Cube"))
        self.assertFalse(ingredients_match("Milk", "Coconut Milk"))

    def test_parse_pantry_input_deduplicates(self) -> None:
        items = parse_pantry_input("Tomato, tomatoes,  olive oil; Garlic\nGARLIC")
        self.assertEqual(items, ["Tomato", "olive oil", "Garlic"])

    def test_beef_is_excluded_and_never_matches(self) -> None:
        self.assertTrue(is_beef_related("Beef"))
        self.assertTrue(is_beef_related("Lean minced beef"))
        self.assertFalse(is_beef_related("Chicken"))
        self.assertEqual(parse_pantry_input("Chicken, Beef, Rice"), ["Chicken", "Rice"])
        self.assertFalse(ingredients_match("Beef", "Beef Tomato"))
        beef_recipe = Recipe(
            meal_id="beef-1",
            name="Beef and Tomato Stew",
            ingredients=[IngredientItem("Beef", "500g"), IngredientItem("Tomato", "2")],
        )
        chicken_recipe = Recipe(
            meal_id="chicken-1",
            name="Chicken and Tomato",
            ingredients=[IngredientItem("Chicken", "500g"), IngredientItem("Tomato", "2")],
        )
        self.assertTrue(recipe_contains_beef(beef_recipe))
        self.assertFalse(recipe_contains_beef(chicken_recipe))

    def test_rank_recipes_orders_by_matched_count_and_ratio(self) -> None:
        pantry = ["Eggs", "Onion", "Tomato"]
        recipe_a = Recipe(
            meal_id="1",
            name="Omelette",
            ingredients=[
                IngredientItem("Eggs", "2"),
                IngredientItem("Onion", "1"),
                IngredientItem("Butter", "1 tbsp"),
            ],
        )
        recipe_b = Recipe(
            meal_id="2",
            name="Shakshuka",
            ingredients=[
                IngredientItem("Eggs", "3"),
                IngredientItem("Onion", "1"),
                IngredientItem("Tomato", "2"),
                IngredientItem("Cumin", "1 tsp"),
            ],
        )
        recipe_c = Recipe(
            meal_id="3",
            name="Toast",
            ingredients=[
                IngredientItem("Bread", "2 slices"),
                IngredientItem("Butter", "1 tbsp"),
            ],
        )

        ranked = rank_recipes([recipe_c, recipe_a, recipe_b], pantry)
        self.assertEqual([r.recipe.name for r in ranked], ["Shakshuka", "Omelette", "Toast"])
        self.assertEqual(ranked[0].matched_count, 3)
        self.assertEqual([i.name for i in ranked[0].missing_ingredients], ["Cumin"])


    def test_automatic_main_ingredient_detection(self) -> None:
        self.assertEqual(identify_main_ingredients(["Egg", "Rice", "Onion"]), ["Egg", "Rice"])
        self.assertEqual(identify_main_ingredients(["Chicken", "Rice", "Onion", "Garlic"]), ["Chicken", "Rice"])
        self.assertEqual(identify_main_ingredients(["Paneer", "Tomato", "Onion"]), ["Paneer", "Tomato"])
        self.assertEqual(identify_main_ingredients(["Egg", "Onion"]), ["Egg", "Onion"])

    def test_recipe_must_contain_main_ingredients_not_every_supporting_item(self) -> None:
        pantry = ["Egg", "Rice", "Onion"]
        egg_rice = Recipe("1", "Egg Fried Rice", ingredients=[IngredientItem("Egg"), IngredientItem("Rice"), IngredientItem("Oil")])
        egg_rice_onion = Recipe("2", "Egg Onion Rice", ingredients=[IngredientItem("Egg"), IngredientItem("Rice"), IngredientItem("Onion")])
        egg_onion_only = Recipe("3", "Egg Onion Omelette", ingredients=[IngredientItem("Egg"), IngredientItem("Onion")])
        onion_rice_only = Recipe("4", "Onion Rice", ingredients=[IngredientItem("Rice"), IngredientItem("Onion")])
        main = identify_main_ingredients(pantry)
        def suitable(recipe):
            return all(any(ingredients_match(item, ing.name) for ing in recipe.ingredients) for item in main)
        self.assertTrue(suitable(egg_rice))
        self.assertTrue(suitable(egg_rice_onion))
        self.assertFalse(suitable(egg_onion_only))
        self.assertFalse(suitable(onion_rice_only))

    def test_mealdb_search_returns_recipes_matching_automatically_detected_main_items(self) -> None:
        pantry = ["Egg", "Rice", "Onion"]
        summaries = {
            "Egg": [{"meal_id": "good", "name": "Egg Rice"}, {"meal_id": "partial1", "name": "Egg Onion"}],
            "Rice": [{"meal_id": "good", "name": "Egg Rice"}, {"meal_id": "partial2", "name": "Rice Onion"}],
            "Onion": [{"meal_id": "partial1", "name": "Egg Onion"}, {"meal_id": "partial2", "name": "Rice Onion"}],
        }
        recipes = {
            "good": Recipe("good", "Egg Fried Rice", ingredients=[IngredientItem("Egg"), IngredientItem("Rice"), IngredientItem("Oil")]),
            "partial1": Recipe("partial1", "Egg Onion Omelette", ingredients=[IngredientItem("Egg"), IngredientItem("Onion")]),
            "partial2": Recipe("partial2", "Onion Rice", ingredients=[IngredientItem("Rice"), IngredientItem("Onion")]),
        }
        with patch("mealdb_client.filter_meals_by_ingredient", side_effect=lambda item: summaries[item]), \
             patch("mealdb_client.lookup_meal_by_id", side_effect=lambda meal_id: recipes[meal_id]), \
             patch("mealdb_client._forkue_search", return_value=[]):
            found, warnings = search_recipes_by_pantry(pantry, max_candidates=10)
        self.assertEqual({recipe.meal_id for recipe in found}, {"good"})

    def test_vegetarian_and_non_vegetarian_classification(self) -> None:
        veg = Recipe("veg", "Vegetable Rice", ingredients=[IngredientItem("Rice"), IngredientItem("Onion"), IngredientItem("Peas")])
        egg = Recipe("egg", "Egg Fried Rice", ingredients=[IngredientItem("Rice"), IngredientItem("Egg"), IngredientItem("Onion")])
        chicken = Recipe("chicken", "Chicken Rice", ingredients=[IngredientItem("Rice"), IngredientItem("Chicken Breast")])
        self.assertEqual(recipe_diet_type(veg), "Vegetarian")
        self.assertEqual(recipe_diet_type(egg), "Non-Vegetarian")
        self.assertEqual(recipe_diet_type(chicken), "Non-Vegetarian")

    def test_parse_meal_payload_and_steps(self) -> None:
        payload = {
            "idMeal": "52772",
            "strMeal": "Teriyaki Chicken",
            "strCategory": "Chicken",
            "strArea": "Japanese",
            "strInstructions": "STEP 1: Chop chicken.\r\n2. Fry in pan.\r\nServe hot.",
            "strMealThumb": "https://example.com/img.jpg",
            "strYoutube": "https://www.youtube.com/watch?v=abc123",
            "strIngredient1": "Chicken",
            "strMeasure1": "500g",
            "strIngredient2": "Soy Sauce",
            "strMeasure2": "3 tbsp",
            "strIngredient3": "",
            "strMeasure3": "",
        }
        recipe = parse_meal_payload(payload)
        self.assertEqual(recipe.meal_id, "52772")
        self.assertEqual(len(recipe.ingredients), 2)
        steps = split_instruction_steps(recipe.instructions)
        self.assertEqual(steps, ["Chop chicken.", "Fry in pan.", "Serve hot."])

    def test_combined_weekly_shopping_list(self) -> None:
        pantry = ["Eggs", "Salt"]
        pasta = Recipe(
            meal_id="10",
            name="Tomato Pasta",
            ingredients=[
                IngredientItem("Pasta", "200g"),
                IngredientItem("Tomatoes", "3"),
                IngredientItem("Salt", "1 tsp"),
            ],
        )
        salad = Recipe(
            meal_id="11",
            name="Tomato Egg Salad",
            ingredients=[
                IngredientItem("Tomato", "2"),
                IngredientItem("Eggs", "2"),
                IngredientItem("Olive Oil", "1 tbsp"),
            ],
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            store_path = Path(tmp_dir) / "state.json"
            state = load_state(store_path)
            assign_meal_plan_slot(state, "Monday", "Dinner", pasta, store_path)
            assign_meal_plan_slot(state, "Tuesday", "Lunch", salad, store_path)

            reloaded = load_state(store_path)
            shopping = build_combined_shopping_list(reloaded["meal_plan"], pantry)
            names = [item.name for item in shopping]
            self.assertEqual(names, ["Olive Oil", "Pasta", "Tomatoes"])
            tomato_item = next(item for item in shopping if item.name == "Tomatoes")
            self.assertEqual(tomato_item.combined_measures, "3 + 2")
            self.assertEqual(len(tomato_item.used_in), 2)

    def test_favourites_persistence(self) -> None:
        recipe = Recipe(
            meal_id="99",
            name="Garlic Rice",
            ingredients=[IngredientItem("Rice", "1 cup")],
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            store_path = Path(tmp_dir) / "state.json"
            state = load_state(store_path)
            add_favourite(state, recipe, store_path)
            loaded = load_state(store_path)
            self.assertIn("99", loaded["favourites"])

            remove_favourite(loaded, "99", store_path)
            reloaded = load_state(store_path)
            self.assertNotIn("99", reloaded["favourites"])

    def test_auth_demo_and_registration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            auth_path = Path(tmp_dir) / "auth_users.json"

            ok, _, demo_user = authenticate_user("demo", "pantry123", auth_path)
            self.assertTrue(ok)
            self.assertIsNotNone(demo_user)

            bad_ok, _, bad_user = authenticate_user("demo", "wrongpass", auth_path)
            self.assertFalse(bad_ok)
            self.assertIsNone(bad_user)

            reg_ok, _, new_user = register_user(
                "Chef_Maya",
                "Maya Rao",
                "secret123",
                "secret123",
                auth_path,
            )
            self.assertTrue(reg_ok)
            self.assertEqual(new_user["username"], "chef_maya")

            dup_ok, _, _ = register_user(
                "chef_maya",
                "Maya Duplicate",
                "secret123",
                "secret123",
                auth_path,
            )
            self.assertFalse(dup_ok)

            login_ok, _, logged_in = authenticate_user("chef_maya", "secret123", auth_path)
            self.assertTrue(login_ok)
            self.assertEqual(logged_in["display_name"], "Maya Rao")
            self.assertTrue(user_storage_path("Chef_Maya").name == "chef_maya.json")

    def test_gemini_uses_current_model(self) -> None:
        self.assertEqual(DEFAULT_GEMINI_MODEL, "gemini-3.8-flash")
        self.assertEqual(FALLBACK_GEMINI_MODELS, ("gemini-3.8-flash",))

    def test_gemini_503_is_temporary_service_error_not_invalid_key(self) -> None:
        error = Exception("503 UNAVAILABLE: model is currently experiencing high demand")
        self.assertTrue(_is_transient_error(error))
        message = _friendly_api_error(error)
        self.assertIn("temporarily overloaded", message)
        self.assertIn("does not mean your API key is invalid", message)

    def test_api_key_cleaning_and_storage(self) -> None:
        self.assertEqual(clean_api_key('  "AIzaTestKey123"  '), "AIzaTestKey123")
        self.assertEqual(resolve_gemini_api_key("  'AIzaCustom' "), "AIzaCustom")
        ok, msg = verify_gemini_api_key("   ")
        self.assertFalse(ok)
        self.assertIn("enter", msg.lower())

        with tempfile.TemporaryDirectory() as tmp_dir:
            store_path = Path(tmp_dir) / "state.json"
            state = load_state(store_path)
            state["gemini_api_key"] = "AIzaPersistedKey"
            from storage import save_state
            save_state(state, store_path)
            reloaded = load_state(store_path)
            self.assertEqual(reloaded["gemini_api_key"], "AIzaPersistedKey")


if __name__ == "__main__":
    unittest.main()
