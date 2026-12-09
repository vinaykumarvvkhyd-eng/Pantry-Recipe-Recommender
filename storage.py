"""Local JSON persistence for pantry items, favourite recipes, and weekly meal plan."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mealdb_client import Recipe
from pantry_logic import DAYS_OF_WEEK, MEAL_SLOTS

DEFAULT_STORAGE_PATH = Path(__file__).resolve().parent / "data" / "pantry_state.json"
USERS_STORAGE_DIR = Path(__file__).resolve().parent / "data" / "users"


def user_storage_path(username: str) -> Path:
    """Return the dedicated JSON storage file path for a logged-in user."""
    safe_name = "".join(ch for ch in username.strip().lower() if ch.isalnum() or ch in "_.-")
    if not safe_name:
        return DEFAULT_STORAGE_PATH
    return USERS_STORAGE_DIR / f"{safe_name}.json"


def _empty_meal_plan() -> dict[str, dict[str, dict[str, Any] | None]]:
    """Build an empty 7-day x 3-slot meal plan skeleton."""
    return {
        day: {slot: None for slot in MEAL_SLOTS}
        for day in DAYS_OF_WEEK
    }


def _default_state() -> dict[str, Any]:
    """Return a clean initial state structure with an empty pantry."""
    return {
        "pantry": [],
        "favourites": {},
        "meal_plan": _empty_meal_plan(),
        "gemini_api_key": "",
    }


def _normalize_loaded_state(raw: Any) -> dict[str, Any]:
    """Ensure loaded JSON matches expected structure without crashing on missing keys."""
    base = _default_state()
    if not isinstance(raw, dict):
        return base

    raw_pantry = raw.get("pantry")
    if isinstance(raw_pantry, list):
        base["pantry"] = [str(item).strip() for item in raw_pantry if str(item).strip()]

    raw_key = raw.get("gemini_api_key")
    if isinstance(raw_key, str):
        base["gemini_api_key"] = raw_key.strip()

    raw_favs = raw.get("favourites")
    if isinstance(raw_favs, dict):
        base["favourites"] = {
            str(mid): payload
            for mid, payload in raw_favs.items()
            if isinstance(payload, dict) and payload.get("meal_id")
        }

    raw_plan = raw.get("meal_plan")
    if isinstance(raw_plan, dict):
        plan = _empty_meal_plan()
        for day in DAYS_OF_WEEK:
            day_data = raw_plan.get(day)
            if not isinstance(day_data, dict):
                continue
            for slot in MEAL_SLOTS:
                slot_data = day_data.get(slot)
                if isinstance(slot_data, dict) and slot_data.get("meal_id"):
                    plan[day][slot] = slot_data
        base["meal_plan"] = plan

    return base


def load_state(path: Path = DEFAULT_STORAGE_PATH) -> dict[str, Any]:
    """Load persisted user state from disk, creating defaults if absent."""
    if not path.exists():
        return _default_state()
    try:
        content = path.read_text(encoding="utf-8")
        parsed = json.loads(content)
        return _normalize_loaded_state(parsed)
    except (OSError, json.JSONDecodeError):
        return _default_state()


def save_state(state: dict[str, Any], path: Path = DEFAULT_STORAGE_PATH) -> None:
    """Persist user state safely to JSON on disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = _normalize_loaded_state(state)
    path.write_text(json.dumps(normalized, indent=2, ensure_ascii=False), encoding="utf-8")


def add_favourite(state: dict[str, Any], recipe: Recipe, path: Path = DEFAULT_STORAGE_PATH) -> None:
    """Save a recipe to favourites and persist."""
    state["favourites"][recipe.meal_id] = recipe.to_dict()
    save_state(state, path)


def remove_favourite(state: dict[str, Any], meal_id: str, path: Path = DEFAULT_STORAGE_PATH) -> None:
    """Remove a recipe from favourites and persist."""
    state["favourites"].pop(str(meal_id), None)
    save_state(state, path)


def assign_meal_plan_slot(
    state: dict[str, Any],
    day: str,
    slot: str,
    recipe: Recipe | None,
    path: Path = DEFAULT_STORAGE_PATH,
) -> None:
    """Assign or clear a recipe in a weekly meal plan slot and persist."""
    if day not in DAYS_OF_WEEK or slot not in MEAL_SLOTS:
        raise ValueError(f"Invalid meal plan slot: {day} / {slot}")
    state["meal_plan"][day][slot] = recipe.to_dict() if recipe is not None else None
    save_state(state, path)
