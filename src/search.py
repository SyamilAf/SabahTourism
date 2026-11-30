"""
Search-interest analytics (Google Trends).

Values are relative: 100 = the month with the most searches for the term in the export window,
measured as a SHARE of all Google searches in Malaysia. A falling index can therefore mean that
other topics grew faster, not necessarily that fewer people searched.
"""
from __future__ import annotations
import re
import numpy as np
import pandas as pd
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
THEMES = [
    ("Not tourism", r"\bfc\b|players|uitm|ukm|universiti|\bvs\b"),
    ("Parks & bookings", r"sabah parks?|park booking|reservation|booking|kinabalu park"),
    ("Accommodation", r"homestay|hotel|resort|club ?med|villa|ausvilla|sulap|lodge|chalet"),
    ("Trip planning", r"pakej|package|percutian|melancong|bercuti|tiket|flight|airport|things to do|"
                      r"what to do|places to visit|attraction|map|peta"),
    ("Places & nature", r"."),
]
THEME_GROUP = {"Places & nature": "Places & nature", "Accommodation": "Accommodation",
               "Trip planning": "Trip planning & bookings", "Parks & bookings": "Trip planning & bookings",
               "Not tourism": "Not tourism"}
PLACES = {
    "Kundasang": (r"kundasang", 5.98, 116.58), "Semporna": (r"semporna|sempurna", 4.48, 118.61),
    "Kota Kinabalu": (r"kota kinabalu|suria sabah|masjid negeri|masjid terapung", 5.98, 116.07),
    "Mabul Island": (r"mabul", 4.25, 118.63), "Manukan Island": (r"manukan", 6.03, 115.99),
    "Mount Kinabalu / Kinabalu Park": (r"mount kinabalu|kinabalu park", 6.07, 116.56),
    "Gunung Emas (Tambunan)": (r"gunung emas", 5.80, 116.40), "Desa Dairy Farm": (r"desa dairy", 5.96, 116.61),
    "Sabah Tea Garden": (r"sabah tea", 5.94, 116.80), "Rumah Terbalik (Tamparuli)": (r"rumah terbalik", 6.13, 116.27),
    "Lok Kawi Zoo": (r"zoo", 5.86, 116.09), "Dayang Bay (Kudat)": (r"dayang", 6.88, 116.85),
    "Mountain Valley Resort (Kundasang)": (r"mountain valley", 5.97, 116.57),
    "Club Med Borneo (Kota Belud)": (r"club ?med", 6.42, 116.36), "Duyung (Kudat)": (r"duyung", 6.90, 116.80),
}
def theme(query: str) -> str:
    for name, pattern in THEMES:
        if re.search(pattern, query):
            return name
    return "Places & nature"
def series(interest: pd.DataFrame) -> pd.DataFrame:
    """Monthly series with rolling average and year-on-year change."""
    s = interest.copy()
    s["period"] = pd.to_datetime(s["period"])
    s = s.set_index("period").sort_index()
    if s.index.to_series().diff().median() < pd.Timedelta(days=20):          # weekly -> monthly
        s = s.resample("MS").agg({"interest": "mean", "partial": "max"})
    s["rolling 12m"] = s["interest"].where(s["partial"] == 0).rolling(12, min_periods=6).mean()
    s["YoY change"] = s["interest"] - s["interest"].shift(12)
    return s
def summary(s: pd.DataFrame) -> dict:
    full = s[s["partial"] == 0]
    last = full.index.max()
    last12 = full["interest"].iloc[-12:].mean()
    prev12 = full["interest"].iloc[-24:-12].mean() if len(full) >= 24 else np.nan
    # linear trend in index points per year
    x = (full.index - full.index[0]).days / 365.25
    slope = np.polyfit(x, full["interest"], 1)[0] if len(full) > 2 else np.nan
    return {
        "last_month": last, "last_value": full.loc[last, "interest"],
        "avg_12m": last12, "avg_prev_12m": prev12, "change_12m": (last12 / prev12 - 1) * 100 if prev12 else None,
        "peak_month": full["interest"].idxmax(), "peak_value": full["interest"].max(),
        "low_month": full["interest"].idxmin(), "low_value": full["interest"].min(),
        "trend_per_year": slope,
    }
def seasonal_profile(s: pd.DataFrame) -> pd.DataFrame:
    """Average index by calendar month, relative to each year's mean (100 = average month)."""
    full = s[s["partial"] == 0].copy()
    full["year"], full["month"] = full.index.year, full.index.month
    full["rel"] = full["interest"] / full.groupby("year")["interest"].transform("mean") * 100
    p = full.groupby("month")["rel"].agg(["mean", "count"]).reindex(range(1, 13))
    p["month_name"] = MONTHS
    return p
def heatmap(s: pd.DataFrame) -> pd.DataFrame:
    h = s.assign(year=s.index.year, month=s.index.month).pivot_table(index="year", columns="month",
                                                                      values="interest")
    h.columns = [MONTHS[c - 1] for c in h.columns]
    return h


def queries(q: pd.DataFrame) -> pd.DataFrame:
    """Top + rising lists combined: one row per query with interest, change and theme."""
    q = q.copy()
    q["theme"] = q["query"].map(theme)
    q["group"] = q["theme"].map(THEME_GROUP)
    q["change_label"] = np.where(q["breakout"] == 1, "Breakout",
                                 q["change_pct"].map(lambda v: "" if pd.isna(v) else f"{v:+.0f}%"))
    return q
def merged_queries(q: pd.DataFrame) -> pd.DataFrame:
    """Unique queries across both lists (top list wins for interest, rising list for change)."""
    q = queries(q).sort_values(["list_type"], ascending=False)   # 'top' before 'rising'
    m = q.drop_duplicates("query", keep="first").copy()
    m["in_top"] = m["query"].isin(q.loc[q["list_type"] == "top", "query"])
    m["in_rising"] = m["query"].isin(q.loc[q["list_type"] == "rising", "query"])
    return m
def theme_share(q: pd.DataFrame, list_type: str = "top") -> pd.DataFrame:
    d = queries(q[q["list_type"] == list_type])
    t = d.groupby("theme").agg(queries=("query", "count"), interest=("interest", "sum")).reset_index()
    t["share %"] = t["interest"] / t["interest"].sum() * 100
    return t.sort_values("interest", ascending=False)
def places(q: pd.DataFrame) -> pd.DataFrame:
    """Places in Sabah named in related searches; interest = that place's most-searched query."""
    m = merged_queries(q)
    rows = []
    for name, (pat, lat, lon) in PLACES.items():
        hit = m[m["query"].str.contains(pat, regex=True)]
        if len(hit):
            best = hit.sort_values("interest", ascending=False).iloc[0]
            rows.append({"place": name, "lat": lat, "lon": lon, "interest": hit["interest"].max(),
                         "queries": len(hit), "top_query": best["query"],
                         "rising": bool(hit["breakout"].any() or (hit["change_pct"] > 0).any())})
    return pd.DataFrame(rows).sort_values("interest", ascending=False) if rows else pd.DataFrame()
def annual_vs_arrivals(s: pd.DataFrame, yearly: pd.DataFrame) -> pd.DataFrame:
    """Average search interest per calendar year (complete months only) next to annual arrivals."""
    full = s[s["partial"] == 0]
    a = full.groupby(full.index.year)["interest"].agg(["mean", "count"]).rename(
        columns={"mean": "Search interest", "count": "months"})
    a = a[a["months"] == 12]
    y = yearly[yearly["Months"] == 12][["Domestic", "International", "Total"]]
    return a.join(y, how="inner")
def lag_correlation(s: pd.DataFrame, monthly_arrivals: pd.Series, max_lag: int = 3) -> pd.DataFrame | None:
    """Correlation of search interest with arrivals k months later (needs 12+ overlapping months)."""
    full = s.loc[s["partial"] == 0, "interest"]
    rows = []
    for k in range(0, max_lag + 1):
        j = pd.concat([full.shift(k), monthly_arrivals], axis=1, join="inner").dropna()
        if len(j) >= 12:
            rows.append({"lag (months)": k, "correlation": j.iloc[:, 0].corr(j.iloc[:, 1]), "months": len(j)})
    return pd.DataFrame(rows) if rows else None
