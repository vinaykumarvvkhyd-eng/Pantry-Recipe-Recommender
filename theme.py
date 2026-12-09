"""Custom CSS theme & HTML helpers for Pantry Recipe Recommender (Saffron & Deep Sage)."""

from __future__ import annotations

import html
import streamlit as st

PALETTE = {
    "bg_cream": "#FAF6EF",
    "bg_sand": "#F2EAE0",
    "card_white": "#FFFFFF",
    "border_warm": "#E5D9C8",
    "sage_deep": "#16302B",
    "sage_mid": "#234942",
    "sage_light": "#8AB8A8",
    "terracotta": "#D95D39",
    "terracotta_dark": "#B84726",
    "turmeric": "#E09F3E",
    "basil_green": "#2D6A4F",
    "basil_bg": "#DDF3E4",
    "coral_red": "#B93822",
    "coral_bg": "#FDE6DF",
    "ink_dark": "#1E2421",
    "ink_muted": "#5C6560",
}


def inject_global_styles() -> None:
    """Inject editorial culinary typography and Saffron & Deep Sage color styling."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {PALETTE["ink_dark"]};
        }}

        h1, h2, h3, .editorial-title {{
            font-family: 'Fraunces', Georgia, serif !important;
            letter-spacing: -0.015em;
        }}

        /* Main canvas warm ambient gradient */
        .stApp {{
            background:
                radial-gradient(circle at 8% 4%, rgba(224, 159, 62, 0.12), transparent 34%),
                radial-gradient(circle at 92% 8%, rgba(45, 106, 79, 0.10), transparent 36%),
                {PALETTE["bg_cream"]};
        }}

        /* Deep Botanical Sage Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {PALETTE["sage_deep"]} 0%, #102420 100%);
            border-right: 1px solid rgba(224, 159, 62, 0.22);
        }}
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] .stMarkdown,
        section[data-testid="stSidebar"] .stCaption {{
            color: #F6F2EA !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="input"],
        section[data-testid="stSidebar"] div[data-baseweb="base-input"],
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background-color: #FAF6EF !important;
            border: 1px solid rgba(224, 159, 62, 0.55) !important;
            border-radius: 10px !important;
        }}
        section[data-testid="stSidebar"] input,
        section[data-testid="stSidebar"] textarea {{
            background-color: transparent !important;
            color: {PALETTE["ink_dark"]} !important;
            -webkit-text-fill-color: {PALETTE["ink_dark"]} !important;
            caret-color: {PALETTE["terracotta"]} !important;
        }}
        section[data-testid="stSidebar"] input::placeholder {{
            color: #6B7280 !important;
            -webkit-text-fill-color: #6B7280 !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="input"] svg,
        section[data-testid="stSidebar"] div[data-baseweb="select"] svg {{
            fill: {PALETTE["sage_deep"]} !important;
            color: {PALETTE["sage_deep"]} !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] span {{
            color: {PALETTE["ink_dark"]} !important;
        }}
        section[data-testid="stSidebar"] .stAlert p,
        section[data-testid="stSidebar"] .stAlert span {{
            color: {PALETTE["ink_dark"]} !important;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            border-radius: 10px !important;
            border: 1px solid rgba(138, 184, 168, 0.32) !important;
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #F6F2EA !important;
            transition: all 0.18s ease;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            border-color: {PALETTE["turmeric"]} !important;
            background-color: rgba(224, 159, 62, 0.22) !important;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="primary"],
        section[data-testid="stSidebar"] button[kind="primaryFormSubmit"] {{
            background: linear-gradient(135deg, {PALETTE["terracotta"]}, {PALETTE["turmeric"]}) !important;
            border: none !important;
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}

        /* Primary & Secondary Buttons on main canvas */
        .stMain .stButton > button {{
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }}
        .stMain .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, {PALETTE["terracotta"]} 0%, #C84B31 100%) !important;
            border: none !important;
            color: #FFFFFF !important;
            box-shadow: 0 4px 12px rgba(217, 93, 57, 0.25);
        }}
        .stMain .stButton > button[kind="primary"]:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 16px rgba(217, 93, 57, 0.35);
        }}
        .stMain .stButton > button[kind="secondary"] {{
            background-color: {PALETTE["card_white"]} !important;
            border: 1px solid {PALETTE["border_warm"]} !important;
            color: {PALETTE["sage_deep"]} !important;
        }}
        .stMain .stButton > button[kind="secondary"]:hover {{
            border-color: {PALETTE["terracotta"]} !important;
            color: {PALETTE["terracotta"]} !important;
        }}

        /* Card containers */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {PALETTE["card_white"]};
            border: 1px solid {PALETTE["border_warm"]} !important;
            border-radius: 16px !important;
            box-shadow: 0 4px 18px rgba(30, 36, 33, 0.045);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
            box-shadow: 0 8px 26px rgba(22, 48, 43, 0.09);
        }}

        /* Recipe grid: equal-height columns and consistent image frames.
           Each Streamlit row contains at most three cards in row-major order. */
        div[data-testid="stHorizontalBlock"] {{
            align-items: stretch !important;
        }}
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {{
            display: flex !important;
            align-items: stretch !important;
            min-width: 0 !important;
        }}
        /* Streamlit columns contain an inner vertical block. Make that block
           stretch to the row height so each bordered recipe card shares the
           same top and bottom edges within its row. */
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"] > div {{
            display: flex !important;
            flex-direction: column !important;
            width: 100% !important;
            flex: 1 1 auto !important;
            align-self: stretch !important;
        }}
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            width: 100% !important;
            height: 100% !important;
            flex: 1 1 auto !important;
        }}

        /* Rounded recipe images with a consistent crop for aligned card tops. */
        div[data-testid="stImage"] img {{
            border-radius: 12px;
            object-fit: cover;
            aspect-ratio: 16 / 10;
        }}

        /* Fixed-size recipe cards: every card has exactly the same height. */
        div[class*="st-key-recipe-card-"] {{
            height: 640px !important;
            min-height: 640px !important;
            max-height: 640px !important;
            overflow: hidden !important;
        }}
        div[class*="st-key-recipe-card-"] div[data-testid="stImage"] {{
            height: 170px !important;
            overflow: hidden !important;
            border-radius: 12px;
        }}
        div[class*="st-key-recipe-card-"] div[data-testid="stImage"] img {{
            width: 100% !important;
            height: 170px !important;
            aspect-ratio: auto !important;
            object-fit: cover !important;
        }}
        .rc-title {{
            font-size: 1.1rem;
            font-weight: 700;
            line-height: 1.35rem;
            height: 2.7rem;               /* always exactly 2 lines */
            overflow: hidden;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
        }}
        .rc-meta {{
            font-size: 0.82rem;
            opacity: 0.7;
            height: 1.3rem;
            line-height: 1.3rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .rc-note {{
            font-size: 0.82rem;
            height: 1.3rem;
            line-height: 1.3rem;
            opacity: 0.85;
            white-space: nowrap;
            overflow: hidden;
        }}
        .rc-chips {{
            height: 5.2rem;               /* same space for every chip block */
            overflow: hidden;
            font-size: 0.88rem;
        }}
        div[class*="st-key-recipe-card-"] div[data-testid="stProgress"] {{
            min-height: 3.6rem;
        }}

        /* Segmented navigation bar */
        div[data-baseweb="button-group"] {{
            background-color: {PALETTE["bg_sand"]} !important;
            padding: 5px;
            border-radius: 14px !important;
            border: 1px solid {PALETTE["border_warm"]};
        }}

        /* Progress bar tint */
        div[data-testid="stProgress"] > div > div > div > div {{
            background: linear-gradient(90deg, {PALETTE["basil_green"]}, {PALETTE["turmeric"]}) !important;
        }}

        /* Metrics cards */
        div[data-testid="stMetric"] {{
            background: {PALETTE["card_white"]};
            border: 1px solid {PALETTE["border_warm"]};
            border-radius: 14px;
            padding: 0.85rem 1rem;
            box-shadow: 0 2px 10px rgba(30, 36, 33, 0.04);
        }}

        /* Custom pill badges & hero banners */
        .hero-banner {{
            background: linear-gradient(125deg, {PALETTE["sage_deep"]} 0%, {PALETTE["sage_mid"]} 58%, #3B5B4F 100%);
            color: #FAF6EF;
            padding: 1.4rem 1.75rem;
            border-radius: 18px;
            border: 1px solid rgba(224, 159, 62, 0.35);
            box-shadow: 0 10px 28px rgba(22, 48, 43, 0.16);
            margin-bottom: 1.15rem;
        }}
        .badge-row {{
            display: flex;
            gap: 0.5rem;
            flex-wrap: wrap;
            margin-bottom: 0.55rem;
        }}
        .pill-code {{
            background: rgba(250, 246, 239, 0.16);
            color: #FAF6EF;
            border: 1px solid rgba(250, 246, 239, 0.25);
            padding: 3px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            letter-spacing: 0.03em;
        }}
        .pill-domain {{
            background: rgba(224, 159, 62, 0.22);
            color: #FFD993;
            border: 1px solid rgba(224, 159, 62, 0.45);
            padding: 3px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
        }}
        .pill-batch {{
            background: rgba(138, 184, 168, 0.20);
            color: #B9E4D5;
            border: 1px solid rgba(138, 184, 168, 0.40);
            padding: 3px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
        }}
        .chip-have {{
            display: inline-block;
            background: {PALETTE["basil_bg"]};
            color: {PALETTE["basil_green"]};
            border: 1px solid rgba(45, 106, 79, 0.22);
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            margin: 2px 4px 2px 0;
        }}
        .chip-miss {{
            display: inline-block;
            background: {PALETTE["coral_bg"]};
            color: {PALETTE["coral_red"]};
            border: 1px solid rgba(185, 56, 34, 0.22);
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            margin: 2px 4px 2px 0;
        }}
        .step-card {{
            display: flex;
            gap: 0.9rem;
            align-items: flex-start;
            background: {PALETTE["card_white"]};
            border: 1px solid {PALETTE["border_warm"]};
            border-left: 4px solid {PALETTE["terracotta"]};
            border-radius: 12px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
        }}
        .step-num {{
            min-width: 28px;
            height: 28px;
            border-radius: 50%;
            background: {PALETTE["terracotta"]};
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .gemini-box {{
            background: linear-gradient(135deg, #FFF8EB 0%, #FDF2DF 100%);
            border: 1px solid #F0CFA0;
            border-left: 4px solid {PALETTE["turmeric"]};
            border-radius: 12px;
            padding: 0.85rem 1rem;
            margin: 0.45rem 0 0.75rem 0;
        }}
        .login-showcase {{
            background: linear-gradient(145deg, {PALETTE["sage_deep"]} 0%, {PALETTE["sage_mid"]} 60%, #3E5448 100%);
            color: #FAF6EF;
            border-radius: 22px;
            padding: 2.2rem 2rem;
            border: 1px solid rgba(224, 159, 62, 0.35);
            box-shadow: 0 18px 40px rgba(22, 48, 43, 0.22);
            height: 100%;
        }}
        .feature-tile {{
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(250, 246, 239, 0.16);
            border-radius: 12px;
            padding: 0.7rem 0.95rem;
            margin-bottom: 0.65rem;
            font-size: 0.9rem;
        }}
        .slot-badge-breakfast {{
            display: inline-block;
            background: #FEF3C7;
            color: #92400E;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        .slot-badge-lunch {{
            display: inline-block;
            background: {PALETTE["basil_bg"]};
            color: {PALETTE["basil_green"]};
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        .slot-badge-dinner {{
            display: inline-block;
            background: {PALETTE["coral_bg"]};
            color: {PALETTE["coral_red"]};
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_chips(items: list[str], kind: str = "have", limit: int = 5) -> str:
    """Return HTML pill chips for matched ('have') or missing ('miss') ingredients."""
    css_class = "chip-have" if kind == "have" else "chip-miss"
    visible = items[:limit]
    chips = [f'<span class="{css_class}">{html.escape(name)}</span>' for name in visible]
    if len(items) > limit:
        chips.append(f'<span class="{css_class}">+{len(items) - limit} more</span>')
    return "".join(chips)
