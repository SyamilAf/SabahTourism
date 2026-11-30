"""
Hotel & accommodation analytics (DOSM RTSA Sabah: NAPIC hotel supply, MOTAC hotel guests,
DOSM domestic tourism survey indicators).

Note: official statistics count hotel GUESTS (occupants / check-ins) and ROOM SUPPLY.
Individual bookings are not published, so demand is measured by guests.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STAR_GROUP = {
    "5-Star": "Star-rated", "4-Star": "Star-rated", "3-Star": "Star-rated", "2-Star": "Star-rated",
    "1-Star": "Star-rated", "3 Orchid": "Orchid (budget)", "2 Orchid": "Orchid (budget)",
    "1 Orchid": "Orchid (budget)", "Unrated": "Unrated",
}
STAR_ORDER = list(STAR_GROUP)


def guests_table(guests: pd.DataFrame, area: str = "Sabah") -> pd.DataFrame:
    g = guests[guests["area"] == area].pivot_table(index="year", columns="guest_type", values="guests", aggfunc="sum")
    for c in ("Domestic", "International"):
        if c not in g:
            g[c] = 0
    g = g[["Domestic", "International"]]
    g["Total"] = g.sum(axis=1)
    g["International share %"] = g["International"] / g["Total"] * 100
    g["Total YoY %"] = g["Total"].pct_change() * 100
    return g


def supply_totals(supply: pd.DataFrame) -> pd.DataFrame:
    s = supply[supply["dimension"] == "star_rating"].groupby("year")[["hotels", "rooms"]].sum()
    s["Rooms per hotel"] = s["rooms"] / s["hotels"]
    return s


def supply_by(supply: pd.DataFrame, dimension: str, year: int) -> pd.DataFrame:
    d = supply[(supply["dimension"] == dimension) & (supply["year"] == year)].copy()
    if dimension == "star_rating":
        d["group"] = d["category"].map(STAR_GROUP).fillna("Unrated")
        d["order"] = d["category"].map({c: i for i, c in enumerate(STAR_ORDER)})
        d = d.sort_values("order")
    d["room share %"] = d["rooms"] / d["rooms"].sum() * 100
    d["rooms per hotel"] = d["rooms"] / d["hotels"]
    return d


def indicator(ind: pd.DataFrame, name: str) -> pd.Series:
    return ind[ind["indicator"] == name].set_index("year")["value"].sort_index()
def demand_supply(guests: pd.DataFrame, supply: pd.DataFrame) -> pd.DataFrame:
    g = guests_table(guests)
    s = supply_totals(supply)
    d = g.join(s, how="inner")
    d["Guests per room"] = d["Total"] / d["rooms"]
    return d
def indexed(df: pd.DataFrame, cols: list[str], base_year: int) -> pd.DataFrame:
    """Index several series to base_year = 100 (puts different units on one axis)."""
    return df[cols].div(df.loc[base_year, cols]) * 100
def spending_mix(ind: pd.DataFrame, year: int) -> pd.DataFrame:
    d = ind[(ind["year"] == year) & ind["indicator"].str.startswith("Domestic spend:")].copy()
    d["component"] = d["indicator"].str.replace("Domestic spend: ", "", regex=False).str.capitalize()
    d["share %"] = d["value"] / d["value"].sum() * 100
    return d.sort_values("value", ascending=False)
def accommodation_spend(ind: pd.DataFrame) -> pd.DataFrame:
    """Inbound vs domestic spending on accommodation and F&B services (RM million) + share of total."""
    out = {}
    for who in ("Inbound", "Domestic"):
        d = ind[ind["indicator"].str.startswith(f"{who} expenditure:")]
        if d.empty:
            continue
        tot = d.groupby("year")["value"].sum()
        acc = d[d["indicator"].str.contains("accommodation")].set_index("year")["value"]
        out[(who, "RM million")] = acc
        out[(who, "share %")] = acc / tot * 100
    return pd.DataFrame(out)
def guests_per_arrival(guests: pd.DataFrame, yearly_arrivals: pd.DataFrame) -> pd.DataFrame:
    """Hotel guests (check-ins) per visitor arrival, by visitor type."""
    g = guests_table(guests)
    a = yearly_arrivals[yearly_arrivals["Months"] == 12]
    d = g[["Domestic", "International", "Total"]].join(
        a[["Domestic", "International", "Total"]], lsuffix=" guests", rsuffix=" arrivals", how="inner")
    for c in ("Domestic", "International", "Total"):
        d[f"{c} ratio"] = d[f"{c} guests"] / d[f"{c} arrivals"]
    return d
def project_guests(ratios: pd.DataFrame, arrivals: dict[int, dict], base_year: int | None = None) -> pd.DataFrame:
    """
    Estimate hotel guests for years without published guest data:
        guests_est = arrivals x (guests per arrival in the latest published year)
    `arrivals` = {year: {"Domestic": n, "International": n}}.
    """
    base_year = base_year or int(ratios.index.max())
    r = ratios.loc[base_year]
    rows = []
    for y, a in sorted(arrivals.items()):
        dom = a["Domestic"] * r["Domestic ratio"]
        intl = a["International"] * r["International ratio"]
        rows.append({"year": y, "Domestic": dom, "International": intl, "Total": dom + intl})
    return pd.DataFrame(rows).set_index("year") if rows else pd.DataFrame()
