"""Client for interacting with the free TheMealDB API (no API key required)."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

import requests

BASE_URL = "https://www.themealdb.com/api/json/v1/1"
REQUEST_TIMEOUT = 10

# Common ingredient aliases where TheMealDB uses plural or specific names.
INGREDIENT_QUERY_ALIASES: dict[str, list[str]] = {
    "potato": ["potatoes", "potato"],
    "potatoes": ["potatoes", "potato"],
    "tomato": ["tomatoes", "tomato", "cherry_tomatoes"],
    "tomatoes": ["tomatoes", "tomato", "cherry_tomatoes"],
    "egg": ["eggs", "egg"],
    "eggs": ["eggs", "egg"],
    "onion": ["onion", "onions", "red_onions"],
    "onions": ["onions", "onion", "red_onions"],
    "chicken": ["chicken", "chicken_breast", "chicken_thighs"],
    "pasta": ["pasta", "spaghetti", "penne_rigate", "macaroni", "fusilli", "tagliatelle"],
    "cheese": ["cheese", "cheddar_cheese", "parmesan_cheese", "mozzarella", "feta"],
    "fish": ["salmon", "cod", "tuna", "haddock", "white_fish_fillets", "fish_fillets", "mackerel"],
    "noodles": ["noodles", "rice_noodles", "egg_noodles", "udon_noodles"],
    "noodle": ["noodles", "rice_noodles", "egg_noodles", "udon_noodles"],
    "bread": ["bread", "white_bread", "wholegrain_bread", "baguette"],
    "beans": ["kidney_beans", "black_beans", "cannellini_beans", "baked_beans", "green_beans"],
    "bean": ["kidney_beans", "black_beans", "cannellini_beans", "baked_beans", "green_beans"],
    "lentils": ["lentils", "red_lentils", "green_lentils", "puy_lentils"],
    "lentil": ["lentils", "red_lentils", "green_lentils", "puy_lentils"],
    "flour": ["plain_flour", "flour", "self-raising_flour", "bread_flour"],
    "sugar": ["sugar", "caster_sugar", "granulated_sugar", "brown_sugar"],
    "rice": ["rice", "basmati_rice", "jasmine_rice", "brown_rice"],
    "bell pepper": ["red_pepper", "green_pepper", "yellow_pepper"],
    "capsicum": ["red_pepper", "green_pepper", "yellow_pepper"],
    "chili": ["red_chilli", "green_chilli", "chilli"],
    "chilli": ["red_chilli", "green_chilli", "chilli"],
    "cilantro": ["cilantro", "coriander"],
    "coriander": ["coriander", "cilantro"],
    "zucchini": ["zucchini", "courgettes"],
    "courgette": ["courgettes", "zucchini"],
    "eggplant": ["aubergine", "eggplant"],
    "aubergine": ["aubergine", "eggplant"],
    "mushroom": ["mushrooms", "mushroom"],
    "mushrooms": ["mushrooms", "mushroom"],
    "carrot": ["carrots", "carrot"],
    "carrots": ["carrots", "carrot"],
    "pea": ["peas", "pea"],
    "peas": ["peas", "pea"],
    "olive oil": ["olive_oil", "extra_virgin_olive_oil"],
}


@dataclass
class IngredientItem:
    """Single recipe ingredient with its measurement."""

    name: str
    measure: str = ""


@dataclass
class Recipe:
    """Normalized recipe model parsed from TheMealDB responses."""

    meal_id: str
    name: str
    category: str = ""
    area: str = ""
    instructions: str = ""
    thumb_url: str = ""
    youtube_url: str = ""
    source_url: str = ""
    tags: list[str] = field(default_factory=list)
    ingredients: list[IngredientItem] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize recipe into a JSON-compatible dictionary."""
        return {
            "meal_id": self.meal_id,
            "name": self.name,
            "category": self.category,
            "area": self.area,
            "instructions": self.instructions,
            "thumb_url": self.thumb_url,
            "youtube_url": self.youtube_url,
            "source_url": self.source_url,
            "tags": list(self.tags),
            "ingredients": [
                {"name": item.name, "measure": item.measure}
                for item in self.ingredients
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Recipe":
        """Reconstruct a Recipe from a serialized dictionary."""
        raw_ingredients = data.get("ingredients", [])
        ingredients = [
            IngredientItem(
                name=str(item.get("name", "")).strip(),
                measure=str(item.get("measure", "")).strip(),
            )
            for item in raw_ingredients
            if str(item.get("name", "")).strip()
        ]
        return cls(
            meal_id=str(data.get("meal_id", "")),
            name=str(data.get("name", "")),
            category=str(data.get("category", "")),
            area=str(data.get("area", "")),
            instructions=str(data.get("instructions", "")),
            thumb_url=str(data.get("thumb_url", "")),
            youtube_url=str(data.get("youtube_url", "")),
            source_url=str(data.get("source_url", "")),
            tags=[str(tag) for tag in data.get("tags", []) if str(tag).strip()],
            ingredients=ingredients,
        )


def parse_meal_payload(meal: dict[str, Any]) -> Recipe:
    """Convert a raw TheMealDB meal object into a normalized Recipe."""
    ingredients: list[IngredientItem] = []
    for idx in range(1, 21):
        raw_name = (meal.get(f"strIngredient{idx}") or "").strip()
        raw_measure = (meal.get(f"strMeasure{idx}") or "").strip()
        if raw_name:
            ingredients.append(IngredientItem(name=raw_name, measure=raw_measure))

    raw_tags = (meal.get("strTags") or "").strip()
    tags = [tag.strip() for tag in raw_tags.split(",") if tag.strip()]

    return Recipe(
        meal_id=str(meal.get("idMeal", "")).strip(),
        name=(meal.get("strMeal") or "Untitled Recipe").strip(),
        category=(meal.get("strCategory") or "").strip(),
        area=(meal.get("strArea") or "").strip(),
        instructions=(meal.get("strInstructions") or "").strip(),
        thumb_url=(meal.get("strMealThumb") or "").strip(),
        youtube_url=(meal.get("strYoutube") or "").strip(),
        source_url=(meal.get("strSource") or "").strip(),
        tags=tags,
        ingredients=ingredients,
    )



def is_beef_related(value: str) -> bool:
    """Return True for any ingredient or recipe label explicitly containing beef."""
    return bool(re.search(r"\bbeef\b", str(value or ""), flags=re.IGNORECASE))


def recipe_contains_beef(recipe: Recipe) -> bool:
    """Exclude beef recipes even when another pantry ingredient also matches."""
    if is_beef_related(recipe.name):
        return True
    return any(is_beef_related(item.name) for item in recipe.ingredients)


_NON_VEGETARIAN_TERMS = {
    "chicken", "turkey", "duck", "goose", "pork", "bacon", "ham", "lamb",
    "mutton", "goat", "venison", "rabbit", "sausage", "beef", "steak",
    "mince", "meat", "fish", "salmon", "tuna", "cod", "prawn", "shrimp",
    "crab", "lobster", "mussel", "oyster", "clam", "squid", "octopus",
    "anchovy", "sardine", "gelatin", "lard", "egg", "eggs",
}

def recipe_diet_type(recipe: Recipe) -> str:
    """Classify recipes using common Indian convention: eggs are non-vegetarian."""
    for item in recipe.ingredients:
        normalized = re.sub(r"[^a-z ]", " ", item.name.lower())
        words = set(normalized.split())
        if words & _NON_VEGETARIAN_TERMS:
            return "Non-Vegetarian"
    return "Vegetarian"


def split_instruction_steps(instructions: str) -> list[str]:
    """Split provider instructions into readable steps without dropping content.

    Handles numbered steps, HTML breaks, paragraph breaks, and long single-
    paragraph instructions returned by recipe APIs.
    """
    if not instructions or not instructions.strip():
        return []

    text = instructions.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<\s*br\s*/?\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</\s*p\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*p(?:\s+[^>]*)?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\n?\s*(?=(?:step\s*\d+[:.)-]|\d+[.)])\s*)", "\n", text, flags=re.IGNORECASE)

    raw_parts = [part.strip(" \t•-") for part in re.split(r"\n+", text) if part.strip()]
    steps: list[str] = []
    for part in raw_parts:
        part = re.sub(r"^(?:step\s*\d+[:.\-\s]*|\d+[.)]\s*)", "", part, flags=re.IGNORECASE).strip()
        if not part:
            continue
        # Some API records put the entire method in one paragraph. Split long
        # text at sentence boundaries; keep short lines as one intentional step.
        if len(raw_parts) == 1:
            sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", part)
            if len(sentences) > 1:
                steps.extend(sentence.strip() for sentence in sentences if sentence.strip())
            else:
                steps.append(part)
        else:
            steps.append(part)

    return steps


def _get_json(
    endpoint: str,
    params: dict[str, str] | None = None,
    timeout: int = REQUEST_TIMEOUT,
) -> dict[str, Any]:
    """Perform a GET request against TheMealDB API and return parsed JSON."""
    url = f"{BASE_URL}/{endpoint}"
    response = requests.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def expand_ingredient_queries(ingredient: str) -> list[str]:
    """Build ordered TheMealDB filter query slugs for a user-supplied ingredient."""
    cleaned = " ".join(ingredient.strip().lower().split())
    if not cleaned:
        return []

    queries: list[str] = []
    if cleaned in INGREDIENT_QUERY_ALIASES:
        queries.extend(INGREDIENT_QUERY_ALIASES[cleaned])

    slug = cleaned.replace(" ", "_")
    if slug not in queries:
        queries.append(slug)

    # Also try simple plural/singular fallback if not already listed.
    if not slug.endswith("s"):
        plural_s = f"{slug}s"
        if plural_s not in queries:
            queries.append(plural_s)
    elif len(slug) > 3:
        singular = slug[:-1]
        if singular not in queries:
            queries.append(singular)

    return queries[:6]


def filter_meals_by_ingredient(ingredient: str) -> list[dict[str, str]]:
    """Fetch summary meal dicts matching a single ingredient from TheMealDB."""
    seen_ids: dict[str, dict[str, str]] = {}
    for query in expand_ingredient_queries(ingredient):
        payload = _get_json("filter.php", params={"i": query})
        meals = payload.get("meals")
        if not meals:
            continue
        for meal in meals:
            meal_id = str(meal.get("idMeal", "")).strip()
            if meal_id and meal_id not in seen_ids:
                seen_ids[meal_id] = {
                    "meal_id": meal_id,
                    "name": (meal.get("strMeal") or "").strip(),
                    "thumb_url": (meal.get("strMealThumb") or "").strip(),
                }

    return list(seen_ids.values())


def lookup_meal_by_id(meal_id: str) -> Recipe | None:
    """Fetch full recipe details for a given TheMealDB meal ID."""
    clean_id = str(meal_id).strip()
    if not clean_id:
        return None
    payload = _get_json("lookup.php", params={"i": clean_id})
    meals = payload.get("meals")
    if not meals:
        return None
    return parse_meal_payload(meals[0])


def fetch_all_ingredients() -> list[str]:
    """Fetch the catalog of known ingredient names from TheMealDB."""
    payload = _get_json("list.php", params={"i": "list"}, timeout=3)
    meals = payload.get("meals") or []
    names = sorted(
        {
            (item.get("strIngredient") or "").strip()
            for item in meals
            if (item.get("strIngredient") or "").strip()
        }
    )
    return names


def _forkue_search(pantry: list[str], limit: int = 20) -> list[Recipe]:
    """Search Forkue's open recipe index and hydrate its recipe cards.

    Forkue documents a free ingredient-search endpoint and CC BY 4.0 recipe-card
    data. Its API returns best fits plus explicit missing ingredients.
    """
    import re as _re
    params = {"have": ",".join(pantry)}
    response = requests.get("https://forkue.com/api/find.php", params=params, timeout=12)
    response.raise_for_status()
    payload = response.json()
    cards = []
    for card in (payload.get("recipes") or [])[:limit]:
        url = str(card.get("url") or "")
        match = _re.search(r"/recipe/([^/]+)/?", url)
        if match:
            cards.append((card, url, match.group(1)))

    def hydrate(entry):
        card, url, slug = entry
        detail_response = requests.get(
            f"https://forkue.com/open/v1/recipes/{slug}.json", timeout=12
        )
        detail_response.raise_for_status()
        detail = detail_response.json()
        ingredients: list[IngredientItem] = []
        for raw in detail.get("ingredients", []):
            text = str(raw).strip()
            if not text:
                continue
            clean = re.sub(r"^\s*(?:\d+\s*)?(?:\d+\s*/\s*\d+\s*)?(?:[¼½¾⅓⅔⅛⅜⅝⅞]\s*)?", "", text)
            clean = re.sub(r"^(?:oz|ounce|ounces|lb|lbs|pound|pounds|g|kg|gram|grams|ml|l|cup|cups|tbsp|tablespoon|tablespoons|tsp|teaspoon|teaspoons)\s+", "", clean, flags=re.I)
            clean = clean.split(",", 1)[0].strip()
            clean = re.sub(r"^(?:of)\s+", "", clean, flags=re.I)
            if clean:
                ingredients.append(IngredientItem(name=clean, measure=text))
        image_data = detail.get("image") or {}
        minutes = detail.get("minutes") or {}
        tags = list(detail.get("diet") or []) + list(detail.get("tags") or [])
        return Recipe(
            meal_id=f"forkue:{slug}",
            name=str(detail.get("name") or card.get("name") or slug.replace("-", " ").title()),
            category=str(detail.get("course") or ""),
            area=str(detail.get("cuisine") or ""),
            instructions=(f"Recipe source: Forkue. Total time: {minutes.get('total', 'N/A')} minutes. "
                          "Open the original recipe link for the complete cooking method."),
            thumb_url=str(image_data.get("thumb") or image_data.get("url") or ""),
            source_url=str(detail.get("url") or url),
            tags=[str(tag) for tag in tags],
            ingredients=ingredients,
        )

    from concurrent.futures import ThreadPoolExecutor, as_completed
    recipes: list[Recipe] = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(hydrate, entry) for entry in cards]
        for future in as_completed(futures):
            try:
                recipes.append(future.result())
            except requests.RequestException:
                continue
    return recipes


def search_recipes_by_pantry(
    pantry_ingredients: list[str],
    max_candidates: int = 100,
) -> tuple[list[Recipe], list[str]]:
    """Find recipes built around automatically inferred main pantry ingredients.

    Supporting ingredients (for example onion, garlic and tomato) improve rank
    but do not all have to occur in the recipe. Every inferred main ingredient
    must occur in the full recipe ingredient list before it can be recommended.
    """
    from pantry_logic import identify_main_ingredients, ingredients_match, normalize_ingredient, rank_recipes

    warnings: list[str] = []
    cleaned_pantry = [
        item.strip() for item in pantry_ingredients
        if item.strip() and not is_beef_related(item)
    ]
    if not cleaned_pantry:
        return [], warnings

    main_ingredients = identify_main_ingredients(cleaned_pantry)
    main_norms = {normalize_ingredient(item) for item in main_ingredients}

    # TheMealDB free API searches one ingredient at a time. Collect the UNION
    # of candidates, then inspect full details and enforce the main-ingredient
    # rule ourselves. Prefer candidates found by more main-ingredient searches.
    candidate_ids: dict[str, dict[str, str]] = {}
    ingredient_result_sets: dict[str, set[str]] = {}
    for ingredient in cleaned_pantry:
        ingredient_ids: set[str] = set()
        try:
            for summary in filter_meals_by_ingredient(ingredient):
                meal_id = str(summary.get("meal_id", "")).strip()
                if meal_id:
                    ingredient_ids.add(meal_id)
                    candidate_ids.setdefault(meal_id, summary)
        except requests.RequestException as exc:
            warnings.append(f"TheMealDB search for '{ingredient}' was unavailable: {exc}")
        ingredient_result_sets[normalize_ingredient(ingredient)] = ingredient_ids

    def main_match_score(meal_id: str) -> int:
        return sum(
            meal_id in ingredient_result_sets.get(norm, set())
            for norm in main_norms
        )

    ordered_ids = sorted(
        candidate_ids,
        key=lambda meal_id: (-main_match_score(meal_id), meal_id),
    )[:max(1, max_candidates * 3)]

    recipes: list[Recipe] = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(lookup_meal_by_id, meal_id): meal_id for meal_id in ordered_ids}
        for future in as_completed(futures):
            meal_id = futures[future]
            try:
                recipe = future.result()
                if recipe and recipe.ingredients and not recipe_contains_beef(recipe):
                    recipes.append(recipe)
            except requests.RequestException as exc:
                warnings.append(f"Could not load TheMealDB recipe #{meal_id}: {exc}")

    # Search the second open source with main ingredients, not every optional
    # pantry item, so it can return dishes that use the defining combination.
    try:
        recipes.extend(_forkue_search(main_ingredients, limit=min(40, max_candidates * 2)))
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        warnings.append(f"The additional open recipe source is temporarily unavailable: {exc}")

    # De-duplicate across providers by normalized recipe title.
    unique: dict[str, Recipe] = {}
    for recipe in recipes:
        if recipe_contains_beef(recipe):
            continue
        key = re.sub(r"[^a-z0-9]+", "", recipe.name.lower())
        if key and key not in unique:
            unique[key] = recipe

    ranked = rank_recipes(list(unique.values()), cleaned_pantry)

    def has_all_main_ingredients(recipe: Recipe) -> bool:
        return all(
            any(
                normalize_ingredient(pantry_item) == main_norm
                and any(ingredients_match(pantry_item, ingredient.name) for ingredient in recipe.ingredients)
                for pantry_item in main_ingredients
            )
            for main_norm in main_norms
        )

    ranked = [item for item in ranked if has_all_main_ingredients(item.recipe)]
    # Keep relevance ordering: main ingredients first, then total pantry overlap.
    ranked.sort(
        key=lambda item: (
            -sum(1 for main in main_ingredients if any(ingredients_match(main, ing.name) for ing in item.recipe.ingredients)),
            -item.matched_pantry_count,
            -item.match_ratio,
            item.recipe.name.lower(),
        )
    )
    return [item.recipe for item in ranked[:max_candidates]], warnings

