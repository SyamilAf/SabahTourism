"""Shared look & feel, cached data access and chart helpers for the public website."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import analytics, database

# Colour-blind-safe categorical slots (validated order). Text never uses series colours.
C_DOM, C_INTL, C_THIRD = "#2a78d6", "#eb6834", "#1baf7a"
C_MUTED, C_INK, C_INK2 = "#b8b7b0", "#0b0b0b", "#52514e"
VT_COLORS = {"Domestic": C_DOM, "International": C_INTL}
SEQ = "Blues"
FONT = "Source Sans Pro, Segoe UI, sans-serif"

CSS = """
<style>
:root { --ink:#0b0b0b; --ink2:#52514e; --line:#e6e5e0; --card:#ffffff; --teal:#0f766e; --deep:#0b3c5d; }
.block-container { padding-top: 1.2rem; max-width: 1280px; }
/* ---------- top navigation bar ---------- */
header[data-testid="stHeader"] { height: 64px;
        background: linear-gradient(90deg, #072a40 0%, #0b3c5d 38%, #0f766e 100%);
        box-shadow: 0 2px 14px rgba(7,42,64,0.25); border-bottom: 3px solid #f6c453; }
header[data-testid="stHeader"] [data-testid="stToolbar"] { height: 64px; align-items: center; }
header [data-testid="stHeaderLogo"], header img[data-testid="stHeaderLogo"] { height: 40px !important; max-width: 280px; }
header [data-testid="stTopNav"] { margin-left: 18px; }
header a[data-testid="stTopNavLink"] { border-radius: 999px; padding: 6px 14px; margin: 0 2px;
        transition: background .15s ease; }
header a[data-testid="stTopNavLink"] * { color: rgba(255,255,255,0.88) !important; font-weight: 600; }
header a[data-testid="stTopNavLink"]:hover { background: rgba(255,255,255,0.14); }
header a[data-testid="stTopNavLink"][aria-current="page"] { background: #ffffff; box-shadow: 0 2px 8px rgba(0,0,0,0.15); }
header a[data-testid="stTopNavLink"][aria-current="page"] * { color: #0b3c5d !important; }
header [data-testid="stToolbar"] button, header [data-testid="stToolbar"] button * { color: #ffffff !important; }
header [data-testid="stToolbar"] button svg { fill: #ffffff !important; }
.block-container { padding-top: 2.6rem; }

/* ---------- page banner ---------- */
.hero { border-radius: 22px; padding: 44px 46px 38px; margin: 10px 0 24px; color: #fff; position: relative; overflow: hidden;
        background: url("data:image/svg+xml;utf8,%3Csvg%20xmlns%3D%27http%3A//www.w3.org/2000/svg%27%20viewBox%3D%270%200%201200%20320%27%20preserveAspectRatio%3D%27xMaxYMax%20slice%27%3E%3Ccircle%20cx%3D%271040%27%20cy%3D%2792%27%20r%3D%2744%27%20fill%3D%27%23fff4d6%27%20opacity%3D%270.30%27/%3E%3Ccircle%20cx%3D%271040%27%20cy%3D%2792%27%20r%3D%2772%27%20fill%3D%27%23fff4d6%27%20opacity%3D%270.09%27/%3E%3Cpath%20d%3D%27M560%20320%20L700%20205%20L745%20228%20L800%20168%20L828%20190%20L852%20132%20L872%20158%20L890%20118%20L908%20150%20L926%20112%20L944%20146%20L962%20126%20L990%20176%20L1040%20196%20L1110%20160%20L1200%20190%20L1200%20320%20Z%27%20fill%3D%27%23ffffff%27%20opacity%3D%270.09%27/%3E%3Cpath%20d%3D%27M700%20320%20L820%20250%20L880%20266%20L960%20226%20L1050%20258%20L1120%20236%20L1200%20252%20L1200%20320%20Z%27%20fill%3D%27%23ffffff%27%20opacity%3D%270.08%27/%3E%3Cpath%20d%3D%27M0%20292%20Q60%20280%20120%20292%20T240%20292%20T360%20292%20T480%20292%20T600%20292%20T720%20292%20T840%20292%20T960%20292%20T1080%20292%20T1200%20292%20L1200%20320%20L0%20320%20Z%27%20fill%3D%27%23ffffff%27%20opacity%3D%270.07%27/%3E%3Cpath%20d%3D%27M0%20304%20Q60%20294%20120%20304%20T240%20304%20T360%20304%20T480%20304%20T600%20304%20T720%20304%20T840%20304%20T960%20304%20T1080%20304%20T1200%20304%20L1200%20320%20L0%20320%20Z%27%20fill%3D%27%23ffffff%27%20opacity%3D%270.07%27/%3E%3C/svg%3E") right bottom / cover no-repeat,
                    radial-gradient(900px 380px at 88% -30%, rgba(255,255,255,0.16), transparent 60%),
                    linear-gradient(120deg, #0b3c5d 0%, #0f766e 58%, #14a085 100%);
        box-shadow: 0 12px 32px rgba(11,60,93,0.20); }
.hero .eyebrow { text-transform: uppercase; letter-spacing: .16em; font-size: .78rem; opacity: .9; font-weight: 700;
        color: #a7e6da; }
.hero h1 { color: #fff; font-size: 2.6rem; line-height: 1.1; margin: .4rem 0 .7rem; font-weight: 800; padding: 0;
        max-width: 820px; letter-spacing: -0.01em; }
.hero p { font-size: 1.12rem; opacity: .95; max-width: 700px; margin: 0; line-height: 1.55; }
.hero .chips { margin-top: 22px; display: flex; gap: 10px; flex-wrap: wrap; }
.hero .chip { background: rgba(255,255,255,0.13); border: 1px solid rgba(255,255,255,0.25); padding: 7px 14px;
        border-radius: 12px; font-size: .88rem; backdrop-filter: blur(2px); }
.hero .chip b { font-size: 1.02rem; margin-right: 4px; color: #ffffff; }
.kpi { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 16px 18px 14px;
       height: 100%; transition: transform .15s ease, box-shadow .15s ease; }
.kpi:hover { transform: translateY(-2px); box-shadow: 0 8px 22px rgba(0,0,0,0.07); }
.kpi .label { color: var(--ink2); font-size: .86rem; font-weight: 600; display: flex; gap: 6px; align-items: center; }
.kpi .value { color: var(--ink); font-size: 1.85rem; font-weight: 700; margin-top: 4px; line-height: 1.15; }
.kpi .sub { color: var(--ink2); font-size: .8rem; margin-top: 6px; }
.pill { display: inline-block; border-radius: 999px; padding: 2px 9px; font-size: .78rem; font-weight: 600; margin-top: 8px; }
.pill.up { background: #e6f4ec; color: #0a6b3d; } .pill.down { background: #fdecea; color: #a8261c; }
.pill.flat { background: #efefec; color: #52514e; }
.section { margin: 30px 0 6px; }
.section .eyebrow { color: var(--teal); text-transform: uppercase; letter-spacing: .12em; font-size: .74rem; font-weight: 700; }
.section h2 { margin: 2px 0 2px; padding: 0; font-size: 1.55rem; color: var(--ink); }
.section p { color: var(--ink2); margin: 0; }
.insight { background: #f6faf9; border: 1px solid #d9ece8; border-left: 4px solid var(--teal); border-radius: 12px;
           padding: 12px 14px; margin-bottom: 10px; color: var(--ink); font-size: .96rem; }
.insight b { color: var(--deep); }
.note { color: var(--ink2); font-size: .82rem; }
.footer { color: var(--ink2); font-size: .8rem; border-top: 1px solid var(--line); margin-top: 40px; padding: 16px 0 6px; }
div[data-testid="stTabs"] button p { font-size: 1rem; font-weight: 600; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data (cached; refreshes automatically when the backend loads new data)
# ---------------------------------------------------------------------------
def data_version() -> str:
    q = database.query("SELECT (SELECT MAX(id) FROM update_logs) a, "
                       "(SELECT COUNT(*) FROM tourism_arrivals) b, (SELECT COUNT(*) FROM annual_arrivals) c")
    return "-".join(map(str, q.iloc[0].tolist()))


@st.cache_data(show_spinner=False)
def _load(version: str) -> dict:
    d = {
        "monthly": database.load_arrivals(),
        "annual": database.load_table("annual_arrivals"),
        "guests": database.load_table("hotel_guests"),
        "supply": database.load_table("hotel_supply"),
        "ind": database.load_table("tourism_indicators"),
        "domestic": database.load_domestic(),
        "sources": database.load_sources(),
        "logs": database.load_logs(500),
    }
    d["yearly"] = analytics.yearly_combined(d["monthly"], d["annual"])
    q = database.load_latest_snapshot("search_queries")
    top = q[q["list_type"] == "top"].sort_values("interest", ascending=False) if not q.empty else q
    d["search_top"] = top["query"].iloc[0] if len(top) else None
    d["markets"] = analytics.markets_by_year(d["monthly"], d["annual"])
    return d


def data() -> dict:
    return _load(data_version())


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------
def fmt(n, digits: int = 2) -> str:
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "-"
    n = float(n)
    if abs(n) >= 1e6:
        return f"{n / 1e6:.{digits}f}M"
    if abs(n) >= 1e4:
        return f"{n / 1e3:.1f}K"
    return f"{n:,.0f}"


def hero(eyebrow: str, title: str, text: str, chips: list[str] | None = None) -> None:
    chip_html = "".join(f'<span class="chip">{c}</span>' for c in (chips or []) if c)
    st.markdown(f'<div class="hero"><div class="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{text}</p>'
                f'<div class="chips">{chip_html}</div></div>', unsafe_allow_html=True)


def section(eyebrow: str, title: str, text: str = "") -> None:
    st.markdown(f'<div class="section"><div class="eyebrow">{eyebrow}</div><h2>{title}</h2>'
                f'{f"<p>{text}</p>" if text else ""}</div>', unsafe_allow_html=True)


def kpi(col, label: str, value: str, growth: float | None = None, sub: str = "", icon: str = "",
        growth_label: str = "") -> None:
    pill = ""
    if growth is not None and not (isinstance(growth, float) and np.isnan(growth)):
        cls, arrow = ("up", "▲") if growth > 0.05 else ("down", "▼") if growth < -0.05 else ("flat", "●")
        pill = f'<span class="pill {cls}">{arrow} {growth:+.1f}% {growth_label}</span>'
    col.markdown(f'<div class="kpi"><div class="label">{icon} {label}</div><div class="value">{value}</div>'
                 f'{pill}{f"<div class=sub>{sub}</div>" if sub else ""}</div>', unsafe_allow_html=True)


def insight(text: str, icon: str = "💡") -> None:
    st.markdown(f'<div class="insight">{icon} {text}</div>', unsafe_allow_html=True)


def footer(d: dict) -> None:
    ok = d["logs"][d["logs"]["status"].isin(["success", "no_change"])]
    last = ok["finished_at"].max() if not ok.empty else "-"
    st.markdown(f'<div class="footer">Sources: Sabah Tourism Board (Immigration Dept Sabah), Department of '
                f'Statistics Malaysia (RTSA Sabah), NAPIC, MOTAC, Google Trends. Data last refreshed: {last}. '
                f'KP44702 Big Data Analytics - Tourism Analytics in Sabah.</div>', unsafe_allow_html=True)


def _has_text(vals) -> bool:
    return vals is not None and len(vals) > 0 and all(isinstance(v, str) for v in list(vals)[:50])


def style(fig: go.Figure, height: int = 380, legend: bool = True, hover: str = "x unified") -> go.Figure:
    # Year labels such as "2024" would make Plotly use a numeric axis and drop labels like "2026*".
    if any(_has_text(getattr(t, "x", None)) for t in fig.data if t.type in ("bar", "scatter")):
        fig.update_xaxes(type="category")
    if any(_has_text(getattr(t, "y", None)) for t in fig.data if t.type in ("bar", "scatter")):
        fig.update_yaxes(type="category")
    titled = bool(fig.layout.title.text)
    if titled:
        fig.update_layout(title=dict(x=0, xanchor="left", y=0.985, yref="container", yanchor="top",
                                     font=dict(size=15, color=C_INK)))
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=(80 if legend else 48) if titled else 36, b=8),
                      hovermode=hover,
                      font=dict(family=FONT, size=13),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
                      showlegend=legend, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hoverlabel=dict(font_family=FONT))
    fig.update_xaxes(showgrid=False, linecolor="rgba(128,128,128,0.35)")
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.15)", zeroline=False)
    return fig


def show(fig: go.Figure, **kw) -> None:
    # topojsonURL: world map shapes are served locally from static/topojson (works without internet)
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "topojsonURL": "app/static/topojson/"}, **kw)


# ---------------------------------------------------------------------------
# Geography for the source-market map
# ---------------------------------------------------------------------------
# ISO-3 code and an approximate capital/centroid (lat, lon) per nationality group.
GEO = {
    "Brunei": ("BRN", 4.9, 114.9), "Philippines": ("PHL", 14.6, 121.0), "Indonesia": ("IDN", -6.2, 106.8),
    "Singapore": ("SGP", 1.35, 103.8), "Thailand": ("THA", 13.75, 100.5), "Vietnam": ("VNM", 21.0, 105.8),
    "China": ("CHN", 39.9, 116.4), "Japan": ("JPN", 35.7, 139.7), "Taiwan": ("TWN", 25.0, 121.5),
    "South Korea": ("KOR", 37.6, 127.0), "India": ("IND", 28.6, 77.2), "Pakistan": ("PAK", 33.7, 73.1),
    "Uzbekistan": ("UZB", 41.3, 69.3), "Iran": ("IRN", 35.7, 51.4), "Saudi Arabia": ("SAU", 24.7, 46.7),
    "Qatar": ("QAT", 25.3, 51.5), "Oman": ("OMN", 23.6, 58.4), "Jordan": ("JOR", 31.9, 35.9),
    "UAE": ("ARE", 24.5, 54.4), "Australia": ("AUS", -33.9, 151.2), "New Zealand": ("NZL", -36.8, 174.8),
    "UK & Ireland": ("GBR", 51.5, -0.1), "Germany": ("DEU", 52.5, 13.4), "France": ("FRA", 48.9, 2.35),
    "Denmark": ("DNK", 55.7, 12.6), "Finland": ("FIN", 60.2, 24.9), "Norway": ("NOR", 59.9, 10.75),
    "Sweden": ("SWE", 59.3, 18.1), "Belgium & Luxembourg": ("BEL", 50.85, 4.35), "Italy": ("ITA", 41.9, 12.5),
    "Switzerland": ("CHE", 46.9, 7.45), "Netherlands": ("NLD", 52.4, 4.9), "Russia": ("RUS", 55.75, 37.6),
    "Spain": ("ESP", 40.4, -3.7), "Hungary": ("HUN", 47.5, 19.0), "Turkey": ("TUR", 39.9, 32.85),
    "United States": ("USA", 38.9, -77.0), "Canada": ("CAN", 45.4, -75.7), "Hong Kong": ("HKG", 22.3, 114.2),
}
SABAH = (5.98, 116.07)   # Kota Kinabalu

# Fixed colour per region (colour follows the entity, never its rank)
REGION_COLORS = {
    "Northeast Asia": "#2a78d6", "Southeast Asia": "#eb6834", "Europe": "#1baf7a", "Oceania": "#eda100",
    "North America": "#e87ba4", "Other Asia": "#6250d6", "Middle East": "#008300", "Others": "#b8b7b0",
    "Unspecified": "#b8b7b0", "(?)": "#f1f1ee",
}

LOG_TICKS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1_000, 2_000, 5_000, 10_000, 20_000, 50_000, 100_000, 200_000, 500_000,
             1_000_000, 2_000_000]


def log_axis(fig: go.Figure, lo: float, hi: float, axis: str = "x") -> None:
    ticks = [t for t in LOG_TICKS if lo / 1.5 <= t <= hi * 1.5]
    upd = dict(type="log", tickvals=ticks, ticktext=[fmt(t) if t >= 1e4 else f"{t:,}" for t in ticks])
    (fig.update_xaxes if axis == "x" else fig.update_yaxes)(**upd)
