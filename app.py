"""Pantry Recipe Recommender (PY-072) — Streamlit Application."""

from __future__ import annotations

import html
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from auth import authenticate_user, register_user
from gemini_helper import (
    clean_api_key,
    resolve_gemini_api_key,
    suggest_ingredient_substitutes,
    verify_gemini_api_key,
)
from mealdb_client import (
    Recipe,
    fetch_all_ingredients,
    search_recipes_by_pantry,
    split_instruction_steps,
    is_beef_related,
    recipe_contains_beef,
    recipe_diet_type,
)
from pantry_logic import (
    DAYS_OF_WEEK,
    MEAL_SLOTS,
    RankedRecipe,
    build_combined_shopping_list,
    evaluate_recipe_against_pantry,
    format_shopping_list_text,
    merge_pantry_items,
    normalize_ingredient,
    ingredients_match,
    identify_main_ingredients,
    parse_pantry_input,
    rank_recipes,
)
from storage import (
    add_favourite,
    assign_meal_plan_slot,
    load_state,
    remove_favourite,
    save_state,
    user_storage_path,
)
from theme import inject_global_styles, render_chips
from chitti import render_chitti

VIEWS = ["Discover Recipes", "Recipe Page", "Favourites", "Weekly Meal Plan"]

QUICK_STAPLES = [
    "Chicken",
    "Eggs",
    "Rice",
    "Onion",
    "Tomato",
    "Garlic",
    "Olive Oil",
    "Pasta",
    "Potato",
    "Cheese",
    "Butter",
    "Milk",
]

st.set_page_config(
    page_title="Pantry Recipe Recommender | PY-072",
    page_icon="🍳",
    layout="wide",
)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_ingredient_catalog() -> list[str]:
    """Fetch and cache the ingredient catalog from TheMealDB on demand."""
    try:
        # Never offer beef-related ingredients in the selectable catalog.
        return [item for item in fetch_all_ingredients() if not is_beef_related(item)]
    except Exception:  # noqa: BLE001
        return []


@st.cache_data(ttl=900, show_spinner=False)
def cached_pantry_search(
    pantry_tuple: tuple[str, ...],
    max_candidates: int,
) -> tuple[list[dict], list[str]]:
    """Cache TheMealDB searches keyed by pantry items and candidate limit."""
    recipes, warnings = search_recipes_by_pantry(
        list(pantry_tuple),
        max_candidates=max_candidates,
    )
    return [recipe.to_dict() for recipe in recipes], warnings


def _init_session_state() -> None:
    """Initialize authentication and UI session state."""
    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None
    if "app_state" not in st.session_state:
        st.session_state["app_state"] = None
    if "active_view" not in st.session_state:
        st.session_state["active_view"] = "Discover Recipes"
    if "search_results" not in st.session_state:
        st.session_state["search_results"] = []
    if "search_warnings" not in st.session_state:
        st.session_state["search_warnings"] = []
    if "selected_recipe" not in st.session_state:
        st.session_state["selected_recipe"] = None
    if "substitute_cache" not in st.session_state:
        st.session_state["substitute_cache"] = {}
    if "user_gemini_key" not in st.session_state:
        st.session_state["user_gemini_key"] = ""
    if "gemini_key_status" not in st.session_state:
        st.session_state["gemini_key_status"] = None
    if "load_catalog_clicked" not in st.session_state:
        st.session_state["load_catalog_clicked"] = False


def _active_storage_path() -> Path:
    """Return the active user's JSON persistence path."""
    user = st.session_state.get("current_user") or {}
    return user_storage_path(str(user.get("username", "demo")))


def _login_user(user_record: dict) -> None:
    """Populate session state for an authenticated user and load their saved data."""
    st.session_state["current_user"] = user_record
    loaded = load_state(_active_storage_path())
    # Clean legacy user data as well as new input paths.
    loaded["pantry"] = [item for item in loaded.get("pantry", []) if not is_beef_related(item)]
    loaded["favourites"] = {
        meal_id: payload for meal_id, payload in loaded.get("favourites", {}).items()
        if not recipe_contains_beef(Recipe.from_dict(payload))
    }
    for day_slots in loaded.get("meal_plan", {}).values():
        for slot, payload in list(day_slots.items()):
            if payload and recipe_contains_beef(Recipe.from_dict(payload)):
                day_slots[slot] = None
    save_state(loaded, _active_storage_path())
    st.session_state["app_state"] = loaded
    st.session_state["user_gemini_key"] = loaded.get("gemini_api_key", "")
    st.session_state["gemini_key_status"] = None
    st.session_state["active_view"] = "Discover Recipes"
    st.session_state["selected_recipe"] = None
    st.session_state["search_results"] = []
    st.session_state["search_warnings"] = []
    st.session_state["substitute_cache"] = {}


def _logout_user() -> None:
    """Clear active user session and return to the login screen."""
    st.session_state["current_user"] = None
    st.session_state["app_state"] = None
    st.session_state["user_gemini_key"] = ""
    st.session_state["gemini_key_status"] = None
    st.session_state["selected_recipe"] = None
    st.session_state["search_results"] = []
    st.session_state["search_warnings"] = []
    st.session_state["substitute_cache"] = {}


def _get_api_key() -> str:
    """Resolve Gemini API key from user state, Streamlit secrets, or env."""
    session_key = clean_api_key(st.session_state.get("user_gemini_key", ""))
    if session_key:
        return session_key
    state = st.session_state.get("app_state") or {}
    saved_key = clean_api_key(str(state.get("gemini_api_key", "")))
    if saved_key:
        return saved_key
    try:
        secret_key = clean_api_key(str(st.secrets.get("GEMINI_API_KEY", "")))
        if secret_key:
            return secret_key
    except Exception:  # noqa: BLE001
        pass
    return resolve_gemini_api_key()


def _save_and_test_api_key(raw_key: str) -> None:
    """Persist the user's Gemini API key and verify live connectivity."""
    cleaned = clean_api_key(raw_key)
    st.session_state["user_gemini_key"] = cleaned
    state = st.session_state.get("app_state")
    if state is not None:
        state["gemini_api_key"] = cleaned
        save_state(state, _active_storage_path())
    if not cleaned:
        st.session_state["gemini_key_status"] = (False, "Please paste a Gemini API key first.")
        return
    ok, msg = verify_gemini_api_key(cleaned)
    st.session_state["gemini_key_status"] = (ok, msg)


def _clear_saved_api_key() -> None:
    """Clear the stored Gemini API key from session and user storage."""
    st.session_state["user_gemini_key"] = ""
    st.session_state["gemini_key_status"] = None
    state = st.session_state.get("app_state")
    if state is not None:
        state["gemini_api_key"] = ""
        save_state(state, _active_storage_path())


def _open_recipe_callback(recipe_dict: dict) -> None:
    """Switch active view to Recipe Page for the chosen recipe."""
    st.session_state["selected_recipe"] = recipe_dict
    st.session_state["active_view"] = "Recipe Page"


def _toggle_favourite_callback(recipe_dict: dict) -> None:
    """Toggle a recipe in saved favourites and persist to JSON."""
    state = st.session_state["app_state"]
    recipe = Recipe.from_dict(recipe_dict)
    path = _active_storage_path()
    if recipe.meal_id in state["favourites"]:
        remove_favourite(state, recipe.meal_id, path)
    else:
        add_favourite(state, recipe, path)


def _invalidate_search_cache() -> None:
    """Clear previous search results whenever the user's pantry changes."""
    st.session_state["search_results"] = []
    st.session_state["search_warnings"] = []


def _add_pantry_items(new_items: list[str]) -> None:
    """Merge ingredients into pantry and persist."""
    state = st.session_state["app_state"]
    state["pantry"] = merge_pantry_items(state["pantry"], new_items)
    save_state(state, _active_storage_path())
    _invalidate_search_cache()


def _remove_pantry_item(item_to_remove: str) -> None:
    """Remove a single ingredient from pantry and persist."""
    state = st.session_state["app_state"]
    state["pantry"] = [item for item in state["pantry"] if item != item_to_remove]
    save_state(state, _active_storage_path())
    _invalidate_search_cache()


def _clear_pantry() -> None:
    """Clear all pantry ingredients and persist."""
    state = st.session_state["app_state"]
    state["pantry"] = []
    save_state(state, _active_storage_path())
    _invalidate_search_cache()


def _sync_catalog_selection() -> None:
    """Immediately add ingredients chosen from the TheMealDB catalog multiselect."""
    picked = st.session_state.get("catalog_picker", [])
    if picked:
        _add_pantry_items(picked)
        st.session_state["catalog_picker"] = []


def _render_login_page() -> None:
    """Render an editorial Saffron & Deep Sage login / registration screen."""
    st.write("")
    spacer_l, col_showcase, col_auth, spacer_r = st.columns([0.4, 2.2, 2.0, 0.4], gap="large")

    with col_showcase:
        st.markdown(
            """
            <div class="login-showcase">
                <div class="badge-row">
                    <span class="pill-code">PY-072</span>
                    <span class="pill-domain">Smart Home &amp; Utilities</span>
                    <span class="pill-batch">Batch B-02</span>
                </div>
                <h1 style="margin:0.35rem 0 0.5rem 0; font-size:2.15rem; color:#FAF6EF;">
                    🍳 Pantry Recipe Recommender
                </h1>
                <p style="opacity:0.86; font-size:1rem; line-height:1.55; margin-bottom:1.35rem;">
                    Turn ingredients already in your kitchen into ranked recipes, guided cooking steps,
                    smart AI substitutes, and a unified weekly grocery list.
                </p>
                <div class="feature-tile">
                    <strong>🔎 Live TheMealDB Discovery</strong><br>
                    <span style="opacity:0.82;">Free, keyless recipe search ranked by how many ingredients you already own.</span>
                </div>
                <div class="feature-tile">
                    <strong>✨ Gemini AI Ingredient Substitutes</strong><br>
                    <span style="opacity:0.82;">Missing an item? Ask Gemini for smart swaps tailored to your pantry.</span>
                </div>
                <div class="feature-tile">
                    <strong>📅 Weekly Meal Plan + One Combined List</strong><br>
                    <span style="opacity:0.82;">Plan Monday–Sunday meals and export one deduplicated shopping checklist.</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_auth:
        with st.container(border=True):
            st.markdown("### Chef Sign In")
            st.caption("Sign in to access your personal pantry, saved favourites, and weekly meal plan.")

            tab_signin, tab_register = st.tabs(["Sign In", "Create Account"])

            with tab_signin:
                with st.form("login_form", enter_to_submit=False):
                    username = st.text_input("Username", placeholder="e.g. demo")
                    password = st.text_input("Password", type="password", placeholder="Enter password")
                    submit_login = st.form_submit_button(
                        "Sign In to Kitchen",
                        type="primary",
                        width="stretch",
                    )
                    if submit_login:
                        ok, msg, record = authenticate_user(username, password)
                        if ok and record:
                            _login_user(record)
                            st.rerun()
                        else:
                            st.error(msg)

                st.divider()
                st.caption("Want to explore immediately? Use the pre-loaded demo chef account (`demo` / `pantry123`):")
                if st.button("✨ Continue as Chef Demo", width="stretch", type="secondary"):
                    ok, msg, record = authenticate_user("demo", "pantry123")
                    if ok and record:
                        _login_user(record)
                        st.rerun()
                    else:
                        st.error(msg)

            with tab_register:
                with st.form("register_form", enter_to_submit=False):
                    new_user = st.text_input("Choose Username", placeholder="e.g. ananya_chef")
                    new_display = st.text_input("Display Name", placeholder="e.g. Ananya")
                    new_pass = st.text_input("Password (min 6 chars)", type="password")
                    new_confirm = st.text_input("Confirm Password", type="password")
                    submit_register = st.form_submit_button(
                        "Create Chef Account",
                        type="primary",
                        width="stretch",
                    )
                    if submit_register:
                        ok, msg, record = register_user(
                            username=new_user,
                            display_name=new_display,
                            password=new_pass,
                            confirm_password=new_confirm,
                        )
                        if ok and record:
                            _login_user(record)
                            st.rerun()
                        else:
                            st.error(msg)


def _render_header() -> None:
    """Render the Saffron & Deep Sage top hero banner with live user metrics."""
    user = st.session_state["current_user"]
    state = st.session_state["app_state"]
    display_name = html.escape(str(user.get("display_name", "Chef")))
    pantry_count = len(state["pantry"])
    fav_count = len(state["favourites"])
    planned_count = sum(
        1
        for day in DAYS_OF_WEEK
        for slot in MEAL_SLOTS
        if state["meal_plan"].get(day, {}).get(slot)
    )

    st.markdown(
        f"""
        <div class="hero-banner">
            <div class="badge-row">
                <span class="pill-code">PY-072</span>
                <span class="pill-domain">Smart Home &amp; Utilities</span>
                <span class="pill-batch">Batch B-02</span>
                <span class="pill-code">👨‍🍳 {display_name}</span>
            </div>
            <h1 style="margin:0; font-size:1.95rem; color:#FAF6EF;">🍳 Pantry Recipe Recommender</h1>
            <p style="margin:0.35rem 0 0 0; opacity:0.86; font-size:0.95rem;">
                Cook with what is already at home · <strong>{pantry_count}</strong> pantry items ·
                <strong>{fav_count}</strong> favourites · <strong>{planned_count}</strong> meals planned this week
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_sidebar() -> None:
    """Render user profile, Pantry Manager, and Gemini API configuration."""
    user = st.session_state["current_user"]
    state = st.session_state["app_state"]

    with st.sidebar:
        u_col, out_col = st.columns([3, 2])
        with u_col:
            st.markdown(f"**👨‍🍳 {user.get('display_name', 'Chef')}**")
            st.caption(f"@{user.get('username', '')}")
        with out_col:
            if st.button("Sign Out", width="stretch"):
                _logout_user()
                st.rerun()

        st.divider()
        st.header("🧺 Your Pantry")
        st.caption("List ingredients you already have at home.")

        with st.form("pantry_add_form", clear_on_submit=True, enter_to_submit=False):
            raw_input = st.text_input(
                "Add ingredients (comma-separated)",
                placeholder="e.g. chicken, garlic, spinach",
            )
            submitted = st.form_submit_button("Add to Pantry", type="primary", width="stretch")
            if submitted and raw_input.strip():
                parsed = parse_pantry_input(raw_input)
                if parsed:
                    _add_pantry_items(parsed)
                    st.rerun()

        if not st.session_state.get("load_catalog_clicked"):
            if st.button("Load TheMealDB Ingredient List", width="stretch"):
                st.session_state["load_catalog_clicked"] = True
                st.rerun()
        else:
            catalog = cached_ingredient_catalog()
            if catalog:
                st.multiselect(
                    "Pick from TheMealDB ingredients (auto-adds)",
                    options=catalog,
                    placeholder="Search ingredients...",
                    key="catalog_picker",
                    on_change=_sync_catalog_selection,
                )
            else:
                st.caption("Ingredient catalog unavailable right now; type ingredients above.")

        st.markdown("**Quick-add staples**")
        staple_cols = st.columns(3)
        existing_lower = {item.lower() for item in state["pantry"]}
        for idx, staple in enumerate(QUICK_STAPLES):
            with staple_cols[idx % 3]:
                already_added = staple.lower() in existing_lower
                if st.button(
                    f"✓ {staple}" if already_added else f"+ {staple}",
                    key=f"staple_{staple}",
                    disabled=already_added,
                    width="stretch",
                ):
                    _add_pantry_items([staple])
                    st.rerun()

        st.divider()
        st.markdown(f"**Current Pantry ({len(state['pantry'])} items)**")
        if not state["pantry"]:
            st.info("Your pantry is empty. Add ingredients above to search recipes.")
        else:
            for idx, item in enumerate(state["pantry"]):
                col_name, col_del = st.columns([4, 1])
                with col_name:
                    st.write(f"• {item}")
                with col_del:
                    if st.button("✕", key=f"remove_pantry_{idx}_{item}", help=f"Remove {item}"):
                        _remove_pantry_item(item)
                        st.rerun()

            if st.button("Clear Pantry", width="stretch"):
                _clear_pantry()
                st.rerun()

        st.divider()
        st.subheader("✨ Gemini AI Substitutes")
        with st.form("sidebar_gemini_key_form", enter_to_submit=False):
            key_entry = st.text_input(
                "Gemini API Key",
                value=st.session_state.get("user_gemini_key", ""),
                type="password",
                placeholder="Paste AIza... key here",
                help="Optional if GEMINI_API_KEY is already set in your environment.",
            )
            save_key_btn = st.form_submit_button(
                "Save & Test Key",
                type="primary",
                width="stretch",
            )
            if save_key_btn:
                with st.spinner("Testing Gemini API key..."):
                    _save_and_test_api_key(key_entry)
                st.rerun()

        active_key = _get_api_key()
        key_status = st.session_state.get("gemini_key_status")
        if key_status is not None:
            ok, msg = key_status
            if ok:
                st.success(msg)
            else:
                st.error(msg)
        elif active_key:
            masked = f"{active_key[:6]}...{active_key[-4:]}" if len(active_key) > 10 else "configured"
            st.success(f"Gemini key ready ({masked}).")
        else:
            st.caption("Paste a Gemini key above and click **Save & Test Key** to enable AI substitutes.")

        if active_key and st.button("Clear Saved Key", width="stretch"):
            _clear_saved_api_key()
            st.rerun()


def _render_recipe_card(ranked: RankedRecipe, key_prefix: str) -> None:
    """Render an elevated recipe card with match progress, ingredient chips, and actions."""
    recipe = ranked.recipe
    state = st.session_state["app_state"]
    is_fav = recipe.meal_id in state["favourites"]

    with st.container(border=True, key=f"recipe-card-{key_prefix}"):
        if recipe.thumb_url:
            st.image(recipe.thumb_url, width="stretch")

        st.markdown(f'<div class="rc-title">{html.escape(recipe.name)}</div>', unsafe_allow_html=True)
        meta_parts = [p for p in [recipe.category, recipe.area] if p]
        st.markdown(
            f'<div class="rc-meta">{html.escape(" · ".join(meta_parts)) if meta_parts else "&nbsp;"}</div>',
            unsafe_allow_html=True,
        )

        # Show a recipe-specific video when the provider supplies one. Otherwise
        # provide a clearly labelled YouTube search rather than inventing a video.
        if recipe.youtube_url:
            with st.expander("🎬 Watch cooking video", expanded=False):
                st.video(recipe.youtube_url)
        else:
            video_query = quote(f"{recipe.name} recipe cooking video")
            st.link_button("▶ Find cooking video", f"https://www.youtube.com/results?search_query={video_query}", width="stretch")

        st.progress(
            ranked.match_ratio,
            text=(
                f"Uses {ranked.matched_pantry_count}/{len(state['pantry']) or 1} pantry items · "
                f"{ranked.matched_count}/{ranked.total_count} recipe ingredients ({ranked.match_percent}%)"
            ),
        )
        main_items = identify_main_ingredients(state["pantry"])
        if main_items and all(any(ingredients_match(main, ing.name) for ing in recipe.ingredients) for main in main_items):
            st.markdown('<div class="rc-note">🌟 Contains all identified main ingredients</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="rc-note">&nbsp;</div>', unsafe_allow_html=True)

        if ranked.matched_ingredients:
            have_html = render_chips([item.name for item in ranked.matched_ingredients], kind="have", limit=4)
            st.markdown(f'<div class="rc-chips"><b>In pantry:</b><br>{have_html}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="rc-chips"></div>', unsafe_allow_html=True)

        if ranked.missing_ingredients:
            miss_html = render_chips([item.name for item in ranked.missing_ingredients], kind="miss", limit=4)
            st.markdown(f'<div class="rc-chips"><b>Missing ({len(ranked.missing_ingredients)}):</b><br>{miss_html}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="rc-chips"><b>✅ You have every ingredient!</b></div>', unsafe_allow_html=True)

        st.write("")
        btn_open, btn_fav = st.columns(2)
        with btn_open:
            st.button(
                "Open Recipe",
                key=f"{key_prefix}_open_{recipe.meal_id}",
                type="primary",
                width="stretch",
                on_click=_open_recipe_callback,
                args=(recipe.to_dict(),),
            )
        with btn_fav:
            st.button(
                "★ Saved" if is_fav else "☆ Save",
                key=f"{key_prefix}_fav_{recipe.meal_id}",
                width="stretch",
                on_click=_toggle_favourite_callback,
                args=(recipe.to_dict(),),
            )


def _render_discover_view() -> None:
    """Render TheMealDB search & ranked recipe recommendations."""
    state = st.session_state["app_state"]
    pantry: list[str] = state["pantry"]

    st.subheader("🔍 Discover Recipes from Your Pantry")
    with st.container(border=True):
        with st.form("discover_quick_pantry_form", clear_on_submit=True, enter_to_submit=False):
            q_col, btn_col = st.columns([4, 1])
            with q_col:
                quick_text = st.text_input(
                    "Enter ingredients you have (comma-separated)",
                    placeholder="e.g. chicken, rice, garlic (press Add & Search)",
                )
            with btn_col:
                st.write("")
                add_and_search = st.form_submit_button(
                    "Add & Search",
                    type="primary",
                    width="stretch",
                )
            if add_and_search and quick_text.strip():
                parsed = parse_pantry_input(quick_text)
                if parsed:
                    _add_pantry_items(parsed)
                    pantry = state["pantry"]
                    with st.spinner("Searching online recipe sources and checking ingredient matches..."):
                        recipe_dicts, warnings = cached_pantry_search(
                            tuple(pantry),
                            st.session_state.get("discover_max_candidates", 25),
                        )
                        st.session_state["search_results"] = recipe_dicts
                        st.session_state["search_warnings"] = warnings
                    st.rerun()

        ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([2.2, 1, 1])
        with ctrl_col1:
            if pantry:
                chips = render_chips(pantry, kind="have", limit=12)
                st.markdown(f"**Active pantry ({len(pantry)}):**<br>{chips}", unsafe_allow_html=True)
            else:
                st.info("Your pantry is currently empty. Type ingredients above or click quick staples in the sidebar.")
        with ctrl_col2:
            max_candidates = st.slider(
                "Max matching recipes to check",
                min_value=5,
                max_value=25,
                value=25,
                step=5,
                key="discover_max_candidates",
            )
        with ctrl_col3:
            main_items = identify_main_ingredients(pantry) if pantry else []
            st.caption("Main ingredients are identified automatically. Recipes must contain: " + (", ".join(main_items) if main_items else "your selected ingredients") + ". Other pantry items are supporting ingredients and improve ranking.")

        act_search, act_sample, act_clear = st.columns([2, 1.5, 1])
        with act_search:
            if st.button("🔎 Search Online Recipes", type="primary", disabled=not pantry, width="stretch"):
                with st.spinner("Searching online recipe sources and checking ingredient matches..."):
                    recipe_dicts, warnings = cached_pantry_search(tuple(pantry), max_candidates)
                    st.session_state["search_results"] = recipe_dicts
                    st.session_state["search_warnings"] = warnings
        with act_sample:
            if st.button("Load Sample Pantry", width="stretch"):
                _add_pantry_items(["Chicken", "Rice", "Onion", "Garlic", "Tomato"])
                st.rerun()
        with act_clear:
            if pantry and st.button("Clear Pantry", key="discover_clear_pantry", width="stretch"):
                _clear_pantry()
                st.rerun()

    for warning in st.session_state.get("search_warnings", []):
        st.warning(warning)

    raw_results: list[dict] = st.session_state.get("search_results", [])
    if not raw_results:
        st.caption("Add your ingredients and click **Search TheMealDB Recipes** to find matching dishes.")
        return

    recipes = [Recipe.from_dict(item) for item in raw_results]
    # Re-verify the automatically inferred main ingredients at the UI boundary.
    # Supporting pantry ingredients are optional and only affect ranking.
    main_items = identify_main_ingredients(pantry)
    ranked_list = [
        item for item in rank_recipes(recipes, pantry)
        if all(any(ingredients_match(main, ing.name) for ing in item.recipe.ingredients) for main in main_items)
        and not recipe_contains_beef(item.recipe)
    ]

    diet_filter = st.selectbox(
        "Recipe type",
        options=["All", "Vegetarian", "Non-Vegetarian"],
        index=0,
        key="discover_diet_filter",
        help="Classification follows common Indian convention: recipes containing egg, meat, fish or seafood are Non-Vegetarian.",
    )
    if diet_filter != "All":
        ranked_list = [r for r in ranked_list if recipe_diet_type(r.recipe) == diet_filter]

    categories = sorted({r.recipe.category for r in ranked_list if r.recipe.category})
    if categories:
        selected_cats = st.multiselect("Filter by category", options=categories, default=[])
        if selected_cats:
            ranked_list = [r for r in ranked_list if r.recipe.category in selected_cats]

    st.markdown(f"**Showing {len(ranked_list)} recipes built around: {', '.join(main_items)}**")
    if not ranked_list:
        st.warning(
            "No recipes containing all identified main ingredients were found in the connected sources. "
            "Supporting ingredients are optional; try a simpler main-ingredient combination if needed."
        )
        return

    # Keep one deterministic ranking, then render row-major: 1–3, 4–6, 7–9.
    # Never render all recipes down separate columns (that creates column-wise order).
    ranked_list = sorted(
        ranked_list,
        key=lambda item: (
            -item.matched_pantry_count,
            -item.match_ratio,
            -item.matched_count,
            len(item.missing_ingredients),
            item.recipe.name.casefold(),
            str(item.recipe.meal_id),
        ),
    )
    for row_start in range(0, len(ranked_list), 3):
        row_items = ranked_list[row_start:row_start + 3]
        columns = st.columns(3, gap="medium")
        for offset, ranked in enumerate(row_items):
            idx = row_start + offset
            with columns[offset]:
                diet_label = recipe_diet_type(ranked.recipe)
                st.caption(f"#{idx + 1} · {diet_label} · {ranked.matched_pantry_count}/{len(pantry)} pantry items")
                _render_recipe_card(ranked, key_prefix=f"discover_{idx}")
        if row_start + 3 < len(ranked_list):
            st.write("")


def _render_recipe_detail_view() -> None:
    """Render full recipe instructions, video link, missing shopping list, and Gemini substitutes."""
    state = st.session_state["app_state"]
    pantry: list[str] = state["pantry"]
    selected = st.session_state.get("selected_recipe")

    if not selected:
        st.info("No recipe selected yet. Open any recipe from **Discover Recipes**, **Favourites**, or **Weekly Meal Plan**.")
        return

    recipe = Recipe.from_dict(selected)
    ranked = evaluate_recipe_against_pantry(recipe, pantry)
    is_fav = recipe.meal_id in state["favourites"]

    with st.container(border=True):
        top_left, top_right = st.columns([1, 2], gap="large")
        with top_left:
            if recipe.thumb_url:
                st.image(recipe.thumb_url, width="stretch")

        with top_right:
            st.subheader(recipe.name)
            badges = [part for part in [recipe.category, recipe.area, *recipe.tags] if part]
            if badges:
                st.caption(" · ".join(badges))

            st.progress(
                ranked.match_ratio,
                text=f"{ranked.matched_count} of {ranked.total_count} ingredients already in your pantry ({ranked.match_percent}%)",
            )

            act1, act2 = st.columns(2)
            with act1:
                st.button(
                    "★ Remove from Favourites" if is_fav else "☆ Save to Favourites",
                    key=f"detail_fav_{recipe.meal_id}",
                    type="secondary" if is_fav else "primary",
                    width="stretch",
                    on_click=_toggle_favourite_callback,
                    args=(recipe.to_dict(),),
                )
            with act2:
                if recipe.youtube_url:
                    st.link_button("▶ Watch Video on YouTube", recipe.youtube_url, width="stretch")
                elif recipe.source_url:
                    st.link_button("🔗 View Original Source", recipe.source_url, width="stretch")

            with st.expander("📅 Add to Weekly Meal Plan", expanded=False):
                p_col1, p_col2, p_col3 = st.columns([2, 2, 1])
                with p_col1:
                    chosen_day = st.selectbox("Day", DAYS_OF_WEEK, key=f"plan_day_{recipe.meal_id}")
                with p_col2:
                    chosen_slot = st.selectbox("Meal Slot", MEAL_SLOTS, key=f"plan_slot_{recipe.meal_id}")
                with p_col3:
                    st.write("")
                    if st.button("Add", key=f"plan_add_{recipe.meal_id}", type="primary", width="stretch"):
                        assign_meal_plan_slot(state, chosen_day, chosen_slot, recipe, _active_storage_path())
                        st.success(f"Added **{recipe.name}** to {chosen_day} ({chosen_slot}).")

    st.write("")
    ing_col, shop_col = st.columns(2, gap="large")

    with ing_col:
        with st.container(border=True):
            st.markdown(f"### ✅ In Your Pantry ({len(ranked.matched_ingredients)})")
            if not ranked.matched_ingredients:
                st.caption("None of this recipe's ingredients are currently in your pantry.")
            else:
                for item in ranked.matched_ingredients:
                    measure = f" — *{item.measure}*" if item.measure else ""
                    st.markdown(f"- **{item.name}**{measure}")

    with shop_col:
        with st.container(border=True):
            st.markdown(f"### 🛒 Missing Items Shopping List ({len(ranked.missing_ingredients)})")
            if not ranked.missing_ingredients:
                st.success("You already have all ingredients for this recipe!")
            else:
                shopping_lines = [
                    f"- [ ] {item.name} ({item.measure or 'As needed'})"
                    for item in ranked.missing_ingredients
                ]
                st.download_button(
                    "Download Recipe Shopping List (.txt)",
                    data=f"Shopping List for {recipe.name}\n\n" + "\n".join(shopping_lines),
                    file_name=f"{recipe.name.lower().replace(' ', '_')}_shopping_list.txt",
                    mime="text/plain",
                )

                api_key = _get_api_key()
                if not api_key:
                    with st.expander("🔑 Enter Gemini API Key for AI Substitutes", expanded=True):
                        with st.form(f"inline_gemini_form_{recipe.meal_id}", enter_to_submit=False):
                            inline_key = st.text_input(
                                "Paste your Gemini API Key",
                                type="password",
                                placeholder="AIza...",
                            )
                            if st.form_submit_button("Save & Test Key", type="primary", width="stretch"):
                                with st.spinner("Testing Gemini API key..."):
                                    _save_and_test_api_key(inline_key)
                                st.rerun()

                for idx, item in enumerate(ranked.missing_ingredients):
                    measure_label = f" ({item.measure})" if item.measure else ""
                    item_row1, item_row2 = st.columns([3, 2])
                    with item_row1:
                        st.checkbox(
                            f"{item.name}{measure_label}",
                            key=f"recipe_shop_{recipe.meal_id}_{idx}_{item.name}",
                        )
                    with item_row2:
                        if st.button(
                            "✨ Ask Gemini Substitute",
                            key=f"sub_btn_{recipe.meal_id}_{idx}_{item.name}",
                            width="stretch",
                        ):
                            with st.spinner(f"Asking Gemini for substitutes for {item.name}..."):
                                ok, msg = suggest_ingredient_substitutes(
                                    missing_ingredient=item.name,
                                    recipe_name=recipe.name,
                                    pantry_ingredients=pantry,
                                    measure=item.measure,
                                    api_key=api_key,
                                )
                            if ok:
                                st.session_state["substitute_cache"][(recipe.meal_id, item.name)] = msg
                            else:
                                st.session_state["substitute_cache"].pop((recipe.meal_id, item.name), None)
                                st.error(msg)

                    cached_msg = st.session_state["substitute_cache"].get((recipe.meal_id, item.name))
                    if cached_msg:
                        st.markdown(
                            f'<div class="gemini-box"><strong>✨ Gemini Substitutes for {html.escape(item.name)}</strong></div>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(cached_msg)

    st.write("")
    st.markdown("### 👨‍🍳 Cooking Steps")
    steps = split_instruction_steps(recipe.instructions)
    if not steps:
        st.caption("No detailed instructions provided by TheMealDB for this recipe.")
    else:
        for step_num, step_text in enumerate(steps, start=1):
            st.markdown(
                f"""
                <div class="step-card">
                    <div class="step-num">{step_num}</div>
                    <div>{html.escape(step_text)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    st.markdown("### 🎬 Recipe Video")
    if recipe.youtube_url:
        st.video(recipe.youtube_url)
    else:
        video_query = quote(f"{recipe.name} recipe cooking video")
        st.info("This recipe source does not provide a verified video. You can search for videos for this exact recipe.")
        st.link_button("▶ Search YouTube for this recipe", f"https://www.youtube.com/results?search_query={video_query}")


def _render_favourites_view() -> None:
    """Render saved favourite recipes."""
    state = st.session_state["app_state"]
    pantry: list[str] = state["pantry"]
    fav_dicts: dict[str, dict] = state["favourites"]

    st.subheader(f"★ Saved Favourites ({len(fav_dicts)})")
    if not fav_dicts:
        st.info("You haven't saved any favourite recipes yet. Click **☆ Save** on any recipe card.")
        return

    fav_recipes = [Recipe.from_dict(payload) for payload in fav_dicts.values()]
    ranked_favs = rank_recipes(fav_recipes, pantry)

    # Keep favourites in the same predictable top-to-bottom order.
    for idx, ranked in enumerate(ranked_favs):
        st.caption(f"{idx + 1}. Favourite recipe")
        _render_recipe_card(ranked, key_prefix=f"fav_view_{idx}")
        if idx < len(ranked_favs) - 1:
            st.divider()


def _available_recipe_pool() -> dict[str, dict]:
    """Collect known recipes from favourites and recent search results for quick planning."""
    state = st.session_state["app_state"]
    pool: dict[str, dict] = dict(state["favourites"])
    for item in st.session_state.get("search_results", []):
        mid = str(item.get("meal_id", ""))
        if mid and mid not in pool:
            pool[mid] = item
    selected = st.session_state.get("selected_recipe")
    if isinstance(selected, dict) and selected.get("meal_id"):
        pool.setdefault(str(selected["meal_id"]), selected)
    return pool


def _render_weekly_meal_plan_view() -> None:
    """Render the Level Up weekly meal planner and one combined shopping list."""
    state = st.session_state["app_state"]
    pantry: list[str] = state["pantry"]
    meal_plan = state["meal_plan"]

    planned_count = sum(
        1
        for day in DAYS_OF_WEEK
        for slot in MEAL_SLOTS
        if meal_plan.get(day, {}).get(slot)
    )
    combined_items = build_combined_shopping_list(meal_plan, pantry)

    st.subheader("📅 Weekly Meal Plan & Combined Shopping List")
    m1, m2, m3 = st.columns(3)
    m1.metric("Planned Meals", f"{planned_count} / {len(DAYS_OF_WEEK) * len(MEAL_SLOTS)}")
    m2.metric("Missing Ingredients (Combined)", len(combined_items))
    m3.metric("Pantry Items Available", len(pantry))

    recipe_pool = _available_recipe_pool()
    pool_options = list(recipe_pool.keys())

    with st.expander("➕ Quick Assign a Recipe to Any Day & Slot", expanded=planned_count == 0):
        if not pool_options:
            st.info("Search recipes or save favourites first so you can assign them to your weekly plan.")
        else:
            q1, q2, q3, q4 = st.columns([2, 2, 3, 1])
            with q1:
                day_pick = st.selectbox("Day", DAYS_OF_WEEK, key="quick_plan_day")
            with q2:
                slot_pick = st.selectbox("Slot", MEAL_SLOTS, key="quick_plan_slot")
            with q3:
                recipe_pick = st.selectbox(
                    "Recipe",
                    options=pool_options,
                    format_func=lambda mid: recipe_pool[mid]["name"],
                    key="quick_plan_recipe",
                )
            with q4:
                st.write("")
                if st.button("Assign", type="primary", width="stretch"):
                    assign_meal_plan_slot(
                        state,
                        day_pick,
                        slot_pick,
                        Recipe.from_dict(recipe_pool[recipe_pick]),
                        _active_storage_path(),
                    )
                    st.rerun()

    plan_col, shop_col = st.columns([3, 2], gap="large")

    with plan_col:
        header_l, header_r = st.columns([3, 1])
        with header_l:
            st.markdown("### 🗓️ 7-Day Meal Schedule")
        with header_r:
            if planned_count > 0 and st.button("Clear Week", width="stretch"):
                for day in DAYS_OF_WEEK:
                    for slot in MEAL_SLOTS:
                        state["meal_plan"][day][slot] = None
                save_state(state, _active_storage_path())
                st.rerun()

        slot_badge_class = {
            "Breakfast": "slot-badge-breakfast",
            "Lunch": "slot-badge-lunch",
            "Dinner": "slot-badge-dinner",
        }
        for day in DAYS_OF_WEEK:
            with st.container(border=True):
                st.markdown(f"**{day}**")
                slot_cols = st.columns(3)
                for s_idx, slot in enumerate(MEAL_SLOTS):
                    with slot_cols[s_idx]:
                        badge_cls = slot_badge_class.get(slot, "slot-badge-lunch")
                        st.markdown(f'<span class="{badge_cls}">{slot}</span>', unsafe_allow_html=True)
                        slot_data = meal_plan.get(day, {}).get(slot)
                        if not slot_data:
                            st.caption("Empty")
                        else:
                            recipe = Recipe.from_dict(slot_data)
                            ranked = evaluate_recipe_against_pantry(recipe, pantry)
                            st.markdown(f"**{recipe.name}**")
                            st.caption(f"{ranked.matched_count}/{ranked.total_count} in pantry")
                            b1, b2 = st.columns(2)
                            with b1:
                                st.button(
                                    "Open",
                                    key=f"plan_open_{day}_{slot}_{recipe.meal_id}",
                                    width="stretch",
                                    on_click=_open_recipe_callback,
                                    args=(slot_data,),
                                )
                            with b2:
                                if st.button(
                                    "Remove",
                                    key=f"plan_rm_{day}_{slot}_{recipe.meal_id}",
                                    width="stretch",
                                ):
                                    assign_meal_plan_slot(state, day, slot, None, _active_storage_path())
                                    st.rerun()

    with shop_col:
        with st.container(border=True):
            st.markdown("### 🛒 Combined Weekly Shopping List")
            if planned_count == 0:
                st.info("Add recipes to your week to automatically build one combined shopping list.")
            elif not combined_items:
                st.success("All ingredients for your entire weekly meal plan are already in your pantry!")
            else:
                export_text = format_shopping_list_text(combined_items)
                st.download_button(
                    "Download Combined List (.txt)",
                    data=export_text,
                    file_name="weekly_combined_shopping_list.txt",
                    mime="text/plain",
                    type="primary",
                    width="stretch",
                )
                st.caption("Items already in your pantry are automatically excluded.")
                for idx, item in enumerate(combined_items):
                    st.checkbox(
                        f"**{item.name}** — {item.combined_measures}",
                        key=f"weekly_shop_{idx}_{item.normalized_name}",
                    )
                    st.caption(f"Used in: {', '.join(item.used_in)}")


def _chitti_context() -> dict:
    """Snapshot of what is on screen so Chitti (the offline robot) can answer about it."""
    user = st.session_state.get("current_user")
    state = st.session_state.get("app_state")
    ctx: dict = {
        "loggedIn": bool(user),
        "view": st.session_state.get("active_view") if user else None,
        "displayName": str((user or {}).get("display_name", ""))[:30],
        "pantry": [],
        "favourites": 0,
        "planned": 0,
        "results": [],
        "recipe": None,
    }
    if not user or not state:
        return ctx
    try:
        pantry: list[str] = list(state["pantry"])
        ctx["pantry"] = pantry
        ctx["favourites"] = len(state["favourites"])
        ctx["planned"] = sum(
            1
            for day in DAYS_OF_WEEK
            for slot in MEAL_SLOTS
            if state["meal_plan"].get(day, {}).get(slot)
        )

        raw_results = st.session_state.get("search_results") or []
        if raw_results:
            recipes = [Recipe.from_dict(item) for item in raw_results]
            ranked = [r for r in rank_recipes(recipes, pantry) if not recipe_contains_beef(r.recipe)]
            ctx["results"] = [
                {"name": r.recipe.name, "matched": r.matched_count, "total": r.total_count}
                for r in ranked[:5]
            ]

        selected = st.session_state.get("selected_recipe")
        if selected and st.session_state.get("active_view") == "Recipe Page":
            recipe = Recipe.from_dict(selected)
            ranked_one = evaluate_recipe_against_pantry(recipe, pantry)
            ctx["recipe"] = {
                "name": recipe.name,
                "steps": split_instruction_steps(recipe.instructions),
                "ingredients": [{"name": i.name, "measure": i.measure} for i in recipe.ingredients],
                "missing": [i.name for i in ranked_one.missing_ingredients],
            }
    except Exception:  # noqa: BLE001 - the robot must never break the app
        pass
    return ctx


def main() -> None:
    """Entry point for the Streamlit Pantry Recipe Recommender."""
    _init_session_state()
    inject_global_styles()

    if not st.session_state["current_user"]:
        _render_login_page()
        render_chitti(_chitti_context())
        return

    _render_header()
    _render_sidebar()

    st.segmented_control(
        "Navigation",
        options=VIEWS,
        selection_mode="single",
        required=True,
        key="active_view",
        label_visibility="collapsed",
        width="stretch",
    )
    st.write("")

    active_view = st.session_state["active_view"]
    if active_view == "Discover Recipes":
        _render_discover_view()
    elif active_view == "Recipe Page":
        _render_recipe_detail_view()
    elif active_view == "Favourites":
        _render_favourites_view()
    elif active_view == "Weekly Meal Plan":
        _render_weekly_meal_plan_view()

    # Chitti 2.0: floating 3D robot assistant (offline, English + Telugu).
    render_chitti(_chitti_context())


if __name__ == "__main__":
    main()
