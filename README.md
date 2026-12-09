# Pantry Recipe Recommender (PY-072)

Cook with what is already at home — built with Python & Streamlit.

## Features
1. **Pantry Manager** — Add, quick-select, or remove ingredients currently at home (persisted locally in `data/pantry_state.json`).
2. **TheMealDB API Search** — Searches the free TheMealDB API (`themealdb.com`), loads full recipe details, verifies pantry matches, and excludes all beef recipes and ingredients.
3. **Smart Pantry Ranking** — Ranks discovered recipes by how many ingredients are already in your pantry and overall match percentage.
4. **Recipe Page** — Displays step-by-step instructions, YouTube cooking video link & player, matched vs. missing ingredients, and a downloadable shopping list.
5. **Favourites** — Save and revisit favourite recipes across sessions.
6. **Gemini AI Substitutes** — Click **Ask Gemini Substitute** next to any missing ingredient to get tailored substitutes considering your dish and pantry.
7. **Level Up: Weekly Meal Plan** — Assign meals across Monday–Sunday (`Breakfast`, `Lunch`, `Dinner`) and generate **one combined weekly shopping list** automatically excluding pantry items.
8. **Chitti 2.0 — 3D Robot Chef (offline, English + Telugu)** — A floating 3D robot (`chitti.py`, Three.js) that speaks and listens in English and Telugu, explains every part of the website, suggests dishes from your selected pantry ingredients, and guides you through recipes step by step (Next / Previous / Repeat / Stop). It uses **no API and no Gemini**: all knowledge is built in, so replies are instant. Voice uses the browser's built-in speech engine (a Telugu voice must be installed on the device; Microsoft Edge and Chrome on Android include one).

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

Optional environment variable for Gemini substitutes (can also be entered in the app sidebar):
```bash
set GEMINI_API_KEY=your_api_key_here
```


## Recipe search sources and matching

The Discover page combines TheMealDB's free single-ingredient searches with Forkue's open recipe-card ingredient search. Forkue recipe-card data is CC BY 4.0; the app links back to each original recipe as required. TheMealDB free V1 does not provide multi-ingredient filters, so the app unions single-ingredient candidate lists, loads full ingredient lists, and ranks them locally.

Recipes are ranked by the number of selected pantry ingredients they contain. For a pantry with 1–2 items, all selected items must match; for 3–6 items, at least 2 must match. Each card shows the actual matched count and missing recipe ingredients, so a partial match is never presented as an exact match.


## Automatic main-ingredient matching

Recipe discovery automatically identifies recipe-defining ingredients (such as
egg, chicken, fish, paneer, rice, pasta, bread and potatoes). When both a protein
and a staple are selected, recipes must contain those main ingredients. Other
items such as onion, garlic, tomato and herbs are treated as supporting pantry
ingredients: they improve ranking but are not mandatory. When only one main
anchor is selected, one supporting ingredient is paired with it to keep the
recommendations specific. Full recipe ingredient lists are checked before a
recipe is displayed.
