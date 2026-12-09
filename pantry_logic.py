"""Core matching, ranking, and weekly shopping-list aggregation logic."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from mealdb_client import IngredientItem, Recipe, is_beef_related

DAYS_OF_WEEK = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

MEAL_SLOTS = ["Breakfast", "Lunch", "Dinner"]

# Descriptors that qualify the form, cut, color, or variety of a base ingredient
# without turning it into a completely different product (unlike "vinegar" or "stock").
_CULINARY_MODIFIERS = {
    "fresh", "dried", "chopped", "minced", "diced", "sliced", "crushed", "ground",
    "grated", "shredded", "melted", "softened", "frozen", "canned", "tinned",
    "cooked", "raw", "whole", "half", "halved", "quartered", "peeled", "deseeded",
    "large", "medium", "small", "extra", "virgin", "unsalted", "salted", "sweet",
    "ripe", "baby", "cherry", "plum", "roma", "vine", "red", "yellow",
    "white", "green", "brown", "black", "purple", "spring", "kosher", "sea",
    "table", "fine", "coarse", "granulated", "caster", "icing", "confectioner",
    "light", "dark", "heavy", "double", "single", "plain", "all", "purpose",
    "basmati", "jasmine", "arborio", "long", "grain", "short", "wild", "boneless",
    "skinless", "lean", "free", "range", "organic", "cold", "warm", "hot",
    "boiling", "chilled", "breast", "thigh", "leg", "wing", "drumstick", "fillet",
    "clove", "leaf", "sprig", "bunch", "stalk", "floret", "head", "pod", "strip",
    "unsweetened", "skimmed", "skim", "full", "fat", "low", "reduced", "cubed",
    "roasted", "toasted", "blanched", "mashed", "boiled", "baked", "new", "old",
}

# Broad pantry staples that map to specific varieties in TheMealDB recipes.
_CATEGORY_SYNONYMS: dict[str, set[str]] = {
    "pasta": {
        "pasta", "spaghetti", "penne", "penne rigate", "fusilli", "macaroni",
        "rigatoni", "farfalle", "tagliatelle", "linguine", "fettuccine",
        "lasagne sheet", "lasagna sheet",
    },
    "noodle": {
        "noodle", "rice noodle", "rice stick noodle", "egg noodle", "udon noodle",
        "ramen noodle", "glass noodle", "vermicelli",
    },
    "cheese": {
        "cheese", "cheddar", "cheddar cheese", "parmesan", "parmesan cheese",
        "parmigiano", "parmigiano reggiano", "mozzarella", "feta", "gouda",
        "gruyere", "ricotta", "pecorino", "swiss cheese", "monterey jack",
        "cream cheese", "goat cheese",
    },
    "fish": {
        "fish", "salmon", "cod", "tuna", "haddock", "white fish fillet",
        "fish fillet", "mackerel", "seabass", "tilapia", "trout", "sardine",
        "anchovy", "smoked haddock",
    },
    "bean": {
        "bean", "kidney bean", "black bean", "cannellini bean", "baked bean",
        "green bean", "butter bean", "chickpea", "haricot bean",
    },
    "lentil": {"lentil", "red lentil", "green lentil", "puy lentil", "brown lentil"},
    "flour": {"flour", "plain flour", "self raising flour", "bread flour", "all purpose flour"},
    "bell pepper": {"bell pepper", "red pepper", "green pepper", "yellow pepper"},
    "capsicum": {"capsicum", "red pepper", "green pepper", "yellow pepper"},
    "cilantro": {"cilantro", "coriander", "fresh coriander"},
    "coriander": {"coriander", "cilantro", "fresh cilantro"},
    "zucchini": {"zucchini", "courgette"},
    "courgette": {"courgette", "zucchini"},
    "eggplant": {"eggplant", "aubergine"},
    "aubergine": {"aubergine", "eggplant"},
}


def _singularize_token(token: str) -> str:
    """Apply lightweight, safe singularization to a lowercase ingredient word."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("oes"):
        return token[:-2]
    if len(token) > 4 and token.endswith(("ches", "shes", "xes")):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def normalize_ingredient(text: str) -> str:
    """Normalize an ingredient string into canonical lowercase singular tokens."""
    if not text:
        return ""
    cleaned = re.sub(r"\([^)]*\)", " ", text.lower())
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    tokens = [_singularize_token(tok) for tok in cleaned.split() if tok]
    return " ".join(tokens)



# Ingredient families used to infer recipe-defining ingredients from a pantry.
# Produce, aromatics, herbs and seasonings are normally supporting ingredients.
_MAIN_PROTEIN_TERMS = {
    "egg", "chicken", "turkey", "duck", "pork", "lamb", "mutton", "goat",
    "fish", "salmon", "tuna", "cod", "prawn", "shrimp", "crab", "lobster",
    "meat", "sausage", "paneer", "tofu", "tempeh", "chickpea", "bean",
    "lentil", "dal",
}
_MAIN_STAPLE_TERMS = {
    "rice", "pasta", "spaghetti", "noodle", "bread", "potato", "sweet potato",
    "flour", "oat", "oats", "quinoa", "couscous", "barley", "cornmeal",
    "tortilla", "wrap", "麵",
}

def _ingredient_family(ingredient: str) -> str:
    norm = normalize_ingredient(ingredient)
    tokens = set(norm.split())
    if tokens.intersection(_MAIN_PROTEIN_TERMS):
        return "protein"
    if tokens.intersection(_MAIN_STAPLE_TERMS):
        return "staple"
    return "supporting"

def identify_main_ingredients(pantry_ingredients: list[str]) -> list[str]:
    """Infer recipe-defining pantry items; treat aromatics/produce as supporting.

    When the pantry contains both a protein and a staple, all such anchors are
    required (e.g. egg + rice; chicken + rice). Supporting items like onion are
    bonuses, not mandatory. With only one anchor, include one supporting item so
    pairings such as paneer + tomato or egg + onion remain meaningful.
    If no anchor can be recognized, conservatively require the selected items.
    """
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in pantry_ingredients:
        norm = normalize_ingredient(item)
        if norm and norm not in seen and not is_beef_related(item):
            seen.add(norm)
            cleaned.append(item.strip())
    anchors = [item for item in cleaned if _ingredient_family(item) in {"protein", "staple"}]
    if len(anchors) >= 2:
        return anchors
    if len(anchors) == 1:
        supporting = [item for item in cleaned if item not in anchors]
        return anchors + supporting[:1]
    return cleaned

def parse_pantry_input(raw_text: str) -> list[str]:
    """Parse comma- or newline-separated ingredients into a deduplicated list."""
    if not raw_text:
        return []
    parts = re.split(r"[,\n;]+", raw_text)
    seen: set[str] = set()
    result: list[str] = []
    for part in parts:
        display = " ".join(part.strip().split())
        norm = normalize_ingredient(display)
        if norm and not is_beef_related(display) and norm not in seen:
            seen.add(norm)
            result.append(display)
    return result


def merge_pantry_items(existing: list[str], additions: list[str]) -> list[str]:
    """Merge new pantry ingredients into an existing list without duplicates."""
    seen: set[str] = set()
    merged: list[str] = []
    for item in [*existing, *additions]:
        display = " ".join(item.strip().split())
        norm = normalize_ingredient(display)
        if norm and not is_beef_related(display) and norm not in seen:
            seen.add(norm)
            merged.append(display)
    return merged


def ingredients_match(pantry_item: str, recipe_ingredient: str) -> bool:
    """Return True when a pantry item genuinely satisfies a recipe ingredient.

    Prevents false positives such as 'rice' matching 'rice vinegar' or
    'butter' matching 'peanut butter', while allowing culinary modifiers
    (e.g. 'tomato' -> 'cherry tomatoes', 'chicken' -> 'chicken breast')
    and category synonyms (e.g. 'pasta' -> 'spaghetti').
    """
    if is_beef_related(pantry_item) or is_beef_related(recipe_ingredient):
        return False
    pantry_norm = normalize_ingredient(pantry_item)
    recipe_norm = normalize_ingredient(recipe_ingredient)
    if not pantry_norm or not recipe_norm:
        return False
    if pantry_norm == recipe_norm:
        return True

    if pantry_norm in _CATEGORY_SYNONYMS and recipe_norm in _CATEGORY_SYNONYMS[pantry_norm]:
        return True

    pantry_tokens = set(pantry_norm.split())
    recipe_tokens = set(recipe_norm.split())

    if pantry_tokens.issubset(recipe_tokens):
        extra_tokens = recipe_tokens - pantry_tokens
        return extra_tokens.issubset(_CULINARY_MODIFIERS)

    # Also allow a specific pantry entry (e.g. 'cherry tomato') to satisfy
    # a simpler recipe requirement ('tomato') if the extra pantry tokens are modifiers.
    if recipe_tokens.issubset(pantry_tokens):
        extra_tokens = pantry_tokens - recipe_tokens
        return extra_tokens.issubset(_CULINARY_MODIFIERS)

    return False


def is_ingredient_in_pantry(recipe_ingredient: str, pantry_ingredients: list[str]) -> bool:
    """Check whether any item in the user's pantry matches the recipe ingredient."""
    return any(ingredients_match(pantry_item, recipe_ingredient) for pantry_item in pantry_ingredients)


@dataclass
class RankedRecipe:
    """Recipe annotated with pantry match metrics and missing shopping items."""

    recipe: Recipe
    matched_ingredients: list[IngredientItem] = field(default_factory=list)
    missing_ingredients: list[IngredientItem] = field(default_factory=list)
    matched_pantry_items: list[str] = field(default_factory=list)
    matched_count: int = 0
    matched_pantry_count: int = 0
    total_count: int = 0
    match_ratio: float = 0.0

    @property
    def match_percent(self) -> int:
        """Integer percentage of recipe ingredients available in the pantry."""
        return round(self.match_ratio * 100)


def evaluate_recipe_against_pantry(
    recipe: Recipe,
    pantry_ingredients: list[str],
) -> RankedRecipe:
    """Compute matched and missing ingredients for a recipe given the pantry."""
    matched: list[IngredientItem] = []
    missing: list[IngredientItem] = []
    used_pantry: list[str] = []
    used_pantry_seen: set[str] = set()

    for item in recipe.ingredients:
        matching_pantry = [
            p_item for p_item in pantry_ingredients
            if ingredients_match(p_item, item.name)
        ]
        if matching_pantry:
            matched.append(item)
            for p_item in matching_pantry:
                p_norm = normalize_ingredient(p_item)
                if p_norm not in used_pantry_seen:
                    used_pantry_seen.add(p_norm)
                    used_pantry.append(p_item)
        else:
            missing.append(item)

    total = len(recipe.ingredients)
    matched_count = len(matched)
    ratio = (matched_count / total) if total > 0 else 0.0

    return RankedRecipe(
        recipe=recipe,
        matched_ingredients=matched,
        missing_ingredients=missing,
        matched_pantry_items=used_pantry,
        matched_count=matched_count,
        matched_pantry_count=len(used_pantry),
        total_count=total,
        match_ratio=ratio,
    )


def rank_recipes(
    recipes: list[Recipe],
    pantry_ingredients: list[str],
) -> list[RankedRecipe]:
    """Rank recipes by distinct pantry items matched and overall pantry coverage."""
    evaluated = [
        evaluate_recipe_against_pantry(recipe, pantry_ingredients)
        for recipe in recipes
        if recipe.ingredients
    ]
    evaluated.sort(
        key=lambda r: (
            -r.matched_pantry_count,
            -r.match_ratio,
            -r.matched_count,
            len(r.missing_ingredients),
            r.recipe.name.lower(),
        )
    )
    return evaluated


@dataclass
class ShoppingListItem:
    """Aggregated missing ingredient entry for the combined weekly shopping list."""

    name: str
    normalized_name: str
    measures: list[str] = field(default_factory=list)
    used_in: list[str] = field(default_factory=list)

    @property
    def combined_measures(self) -> str:
        """Readable summary of measurements needed across planned meals."""
        clean = [m for m in self.measures if m]
        return " + ".join(clean) if clean else "As needed"


def build_combined_shopping_list(
    meal_plan: dict[str, dict[str, dict[str, Any]]],
    pantry_ingredients: list[str],
) -> list[ShoppingListItem]:
    """Aggregate all missing ingredients across the weekly meal plan into one list."""
    grouped: dict[str, ShoppingListItem] = {}

    for day in DAYS_OF_WEEK:
        day_slots = meal_plan.get(day, {})
        for slot in MEAL_SLOTS:
            recipe_data = day_slots.get(slot)
            if not recipe_data:
                continue
            recipe = Recipe.from_dict(recipe_data)
            meal_label = f"{day[:3]} {slot}: {recipe.name}"

            for ingredient in recipe.ingredients:
                if is_ingredient_in_pantry(ingredient.name, pantry_ingredients):
                    continue

                norm = normalize_ingredient(ingredient.name)
                if not norm:
                    continue

                if norm not in grouped:
                    grouped[norm] = ShoppingListItem(
                        name=ingredient.name.strip(),
                        normalized_name=norm,
                    )

                entry = grouped[norm]
                measure = ingredient.measure.strip()
                if measure:
                    entry.measures.append(measure)
                if meal_label not in entry.used_in:
                    entry.used_in.append(meal_label)

    return sorted(grouped.values(), key=lambda item: item.name.lower())


def format_shopping_list_text(
    items: list[ShoppingListItem],
    title: str = "Weekly Meal Plan - Combined Shopping List",
) -> str:
    """Format combined shopping list items as plain text for export/download."""
    lines = [title, "=" * len(title), ""]
    if not items:
        lines.append("Nothing missing! Everything needed is already in your pantry.")
        return "\n".join(lines)

    for idx, item in enumerate(items, start=1):
        used_summary = "; ".join(item.used_in)
        lines.append(f"{idx}. [ ] {item.name} — {item.combined_measures}")
        if used_summary:
            lines.append(f"       Needed for: {used_summary}")
    return "\n".join(lines)
