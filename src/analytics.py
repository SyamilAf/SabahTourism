"""
Tourism analytics: KPIs, visitor mix, trends, growth and seasonality.
All functions take the long arrivals table from database.load_arrivals().
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def monthly_totals(df: pd.DataFrame) -> pd.DataFrame:
    """One row per month: Domestic, International, Total."""
    m = df.pivot_table(index="period", columns="visitor_type", values="arrivals", aggfunc="sum", fill_value=0)
    for c in ("Domestic", "International"):
        if c not in m:
            m[c] = 0
    m = m[["Domestic", "International"]]
    m["Total"] = m.sum(axis=1)
    m = m.asfreq("MS", fill_value=0) if len(m) > 1 else m
    return m


def yearly_totals(df: pd.DataFrame) -> pd.DataFrame:
    y = df.pivot_table(index="year", columns="visitor_type", values="arrivals", aggfunc="sum", fill_value=0)
    for c in ("Domestic", "International"):
        if c not in y:
            y[c] = 0
    y = y[["Domestic", "International"]]
    y["Total"] = y.sum(axis=1)
    y["Months"] = df.groupby("year")["period"].nunique()
    y["Total YoY %"] = y["Total"].pct_change() * 100
    y["Domestic YoY %"] = y["Domestic"].pct_change() * 100
    y["International YoY %"] = y["International"].pct_change() * 100
    y["International share %"] = y["International"] / y["Total"].replace(0, np.nan) * 100
    return y


def kpis(df: pd.DataFrame, year: int) -> dict:
    """Headline KPIs for a year, compared with the same months of the previous year."""
    cur = df[df["year"] == year]
    months = sorted(cur["month"].unique())
    prev = df[(df["year"] == year - 1) & (df["month"].isin(months))]

    def tot(d, vt=None):
        d = d if vt is None else d[d["visitor_type"] == vt]
        return int(d["arrivals"].sum())

    def growth(a, b):
        return (a - b) / b * 100 if b else None

    total, dom, intl = tot(cur), tot(cur, "Domestic"), tot(cur, "International")
    p_total, p_dom, p_intl = tot(prev), tot(prev, "Domestic"), tot(prev, "International")
    intl_cur = cur[cur["visitor_type"] == "International"]
    named = ~intl_cur["country"].str.startswith("Other") & (intl_cur["country"] != "International (unspecified)")
    top = (intl_cur[named]
           .groupby("country")["arrivals"].sum().sort_values(ascending=False))
    monthly = cur.groupby("month")["arrivals"].sum()
    return {
        "year": year,
        "months_covered": len(months),
        "total": total, "domestic": dom, "international": intl,
        "total_growth": growth(total, p_total),
        "domestic_growth": growth(dom, p_dom),
        "international_growth": growth(intl, p_intl),
        "international_share": intl / total * 100 if total else 0,
        "avg_monthly": total / len(months) if months else 0,
        "peak_month": MONTH_NAMES[int(monthly.idxmax()) - 1] if not monthly.empty else "-",
        "top_market": top.index[0] if not top.empty else "-",
        "top_market_arrivals": int(top.iloc[0]) if not top.empty else 0,
        "markets": int(top.size),
    }


def nationality_table(df: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    d = df[(df["visitor_type"] == "International") & (df["year"].isin(years))]
    t = d.groupby(["country", "region"], as_index=False)["arrivals"].sum()
    t["share %"] = t["arrivals"] / t["arrivals"].sum() * 100
    return t.sort_values("arrivals", ascending=False).reset_index(drop=True)


def region_table(df: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    d = df[(df["visitor_type"] == "International") & (df["year"].isin(years))]
    return d.groupby("region", as_index=False)["arrivals"].sum().sort_values("arrivals", ascending=False)


def market_growth(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """YoY change per international market (same months comparison)."""
    months = df.loc[df["year"] == year, "month"].unique()
    d = df[(df["visitor_type"] == "International") & df["month"].isin(months) & df["year"].isin([year - 1, year])]
    p = d.pivot_table(index="country", columns="year", values="arrivals", aggfunc="sum", fill_value=0)
    if year - 1 not in p or year not in p:
        return pd.DataFrame()
    p = p.rename(columns={year - 1: "previous", year: "current"})
    p["change"] = p["current"] - p["previous"]
    p["growth %"] = np.where(p["previous"] > 0, p["change"] / p["previous"] * 100, np.nan)
    return p.sort_values("current", ascending=False).reset_index()


def seasonal_index(df: pd.DataFrame, exclude_years: tuple = (2020, 2021), visitor_type: str | None = None) -> pd.DataFrame:
    """
    Seasonal index per calendar month (100 = average month).
    Uses ratio-to-yearly-mean so growth across years does not distort it.
    COVID years are excluded by default.
    """
    d = df if visitor_type is None else df[df["visitor_type"] == visitor_type]
    m = d.groupby(["year", "month"])["arrivals"].sum().reset_index()
    full_years = m.groupby("year")["month"].nunique()
    m = m[m["year"].isin(full_years[full_years == 12].index) & ~m["year"].isin(exclude_years)]
    if m.empty:
        return pd.DataFrame(columns=["month", "month_name", "index"])
    m["ratio"] = m["arrivals"] / m.groupby("year")["arrivals"].transform("mean") * 100
    s = m.groupby("month")["ratio"].mean().reindex(range(1, 13)).reset_index()
    s.columns = ["month", "index"]
    s["month_name"] = MONTH_NAMES
    return s


def stl_decompose(series: pd.Series, period: int = 12) -> pd.DataFrame | None:
    """Trend / seasonal / residual decomposition (statsmodels STL)."""
    from statsmodels.tsa.seasonal import STL
    s = series.dropna()
    if len(s) < 2 * period + 1:
        return None
    res = STL(s, period=period, robust=True).fit()
    return pd.DataFrame({"observed": s, "trend": res.trend, "seasonal": res.seasonal, "residual": res.resid})


def heatmap_matrix(df: pd.DataFrame, visitor_type: str | None = None) -> pd.DataFrame:
    d = df if visitor_type is None else df[df["visitor_type"] == visitor_type]
    h = d.pivot_table(index="year", columns="month", values="arrivals", aggfunc="sum")
    h.columns = [MONTH_NAMES[c - 1] for c in h.columns]
    return h


def insights(df: pd.DataFrame, year: int) -> list[str]:
    """Plain-language findings generated from the data."""
    out = []
    k = kpis(df, year)
    period = f"{year}" + ("" if k["months_covered"] == 12 else f" (Jan-{MONTH_NAMES[k['months_covered'] - 1]})")
    if k["total_growth"] is not None:
        direction = "up" if k["total_growth"] >= 0 else "down"
        out.append(f"Total arrivals in {period} are {direction} {abs(k['total_growth']):.1f}% on the same "
                   f"period of {year - 1} ({k['total']:,} visitors).")
    out.append(f"International visitors make up {k['international_share']:.1f}% of arrivals; "
               f"{k['top_market']} is the largest foreign market ({k['top_market_arrivals']:,}).")
    mg = market_growth(df, year)
    if not mg.empty:
        mg = mg[(mg["previous"] >= 5000)]
        if not mg.empty:
            fast = mg.sort_values("growth %", ascending=False).iloc[0]
            slow = mg.sort_values("growth %").iloc[0]
            out.append(f"Fastest-growing market: {fast['country']} ({fast['growth %']:+.1f}%). "
                       f"Weakest: {slow['country']} ({slow['growth %']:+.1f}%).")
    si = seasonal_index(df)
    if not si.empty:
        hi = si.sort_values("index", ascending=False).head(2)["month_name"].tolist()
        lo = si.sort_values("index").head(2)["month_name"].tolist()
        out.append(f"Seasonality: peak months are {', '.join(hi)}; quietest months are {', '.join(lo)}.")
    y = yearly_totals(df)
    full = y[y["Months"] == 12]
    if 2019 in full.index and year in full.index and year != 2019:
        rec = full.loc[year, "Total"] / full.loc[2019, "Total"] * 100
        out.append(f"{year} arrivals are at {rec:.0f}% of the pre-pandemic 2019 level.")
    return out


# ---------------------------------------------------------------------------
# Yearly view combining monthly data and annual reports
# ---------------------------------------------------------------------------
def yearly_combined(monthly: pd.DataFrame, annual: pd.DataFrame) -> pd.DataFrame:
    """
    One row per year with Domestic / International / Total and the basis used:
      1. monthly data covering all 12 months
      2. annual report figure (months_covered = 12)
      3. monthly data for a partial year (year-to-date), flagged as partial
    """
    rows = {}
    if annual is not None and not annual.empty:
        full = annual[annual["months_covered"] == 12]
        for y, g in full.groupby("year"):
            t = g.groupby("visitor_type")["arrivals"].sum()
            rows[y] = {"Domestic": t.get("Domestic", 0), "International": t.get("International", 0),
                       "Months": 12, "Basis": "Annual report"}
    if monthly is not None and not monthly.empty:
        for y, g in monthly.groupby("year"):
            n = g["month"].nunique()
            if n == 12 or y not in rows:
                t = g.groupby("visitor_type")["arrivals"].sum()
                rows[y] = {"Domestic": t.get("Domestic", 0), "International": t.get("International", 0),
                           "Months": n, "Basis": "Monthly data" if n == 12 else f"Jan-{MONTH_NAMES[n - 1]} (YTD)"}
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    df.index.name = "year"
    df["Total"] = df["Domestic"] + df["International"]
    df["International share %"] = df["International"] / df["Total"] * 100
    full = df["Months"] == 12
    df["Total YoY %"] = np.where(full & full.shift(1, fill_value=False), df["Total"].pct_change() * 100, np.nan)
    return df


def same_period_previous(monthly: pd.DataFrame, annual: pd.DataFrame, year: int) -> dict | None:
    """Previous-year figures for the same months as `year` (monthly data, else annual YTD column)."""
    cur = monthly[monthly["year"] == year]
    n = cur["month"].nunique()
    prev = monthly[(monthly["year"] == year - 1) & monthly["month"].isin(cur["month"].unique())]
    if prev["month"].nunique() == n and n:
        t = prev.groupby("visitor_type")["arrivals"].sum()
        by_country = prev[prev["visitor_type"] == "International"].groupby("country")["arrivals"].sum()
    elif annual is not None and not annual.empty and n:
        a = annual[(annual["year"] == year - 1) & (annual["months_covered"] == n)]
        if a.empty:
            return None
        t = a.groupby("visitor_type")["arrivals"].sum()
        by_country = a[a["visitor_type"] == "International"].set_index("country")["arrivals"]
    else:
        return None
    return {"Domestic": t.get("Domestic", 0), "International": t.get("International", 0),
            "Total": t.sum(), "by_country": by_country, "months": n}


def headline(monthly: pd.DataFrame, annual: pd.DataFrame, year: int) -> dict:
    """KPIs for the selected year (monthly YTD if available, else the annual report)."""
    cur = monthly[monthly["year"] == year] if monthly is not None and not monthly.empty else pd.DataFrame()
    if not cur.empty:
        n = cur["month"].nunique()
        t = cur.groupby("visitor_type")["arrivals"].sum()
        intl = cur[cur["visitor_type"] == "International"].groupby("country")["arrivals"].sum()
        mm = cur.groupby("month")["arrivals"].sum()
        peak = MONTH_NAMES[int(mm.idxmax()) - 1]
        prev = same_period_previous(monthly, annual, year)
    else:
        a = annual[(annual["year"] == year) & (annual["months_covered"] == 12)]
        n = 12
        t = a.groupby("visitor_type")["arrivals"].sum()
        intl = a[a["visitor_type"] == "International"].set_index("country")["arrivals"]
        peak = None
        p = annual[(annual["year"] == year - 1) & (annual["months_covered"] == 12)]
        prev = None if p.empty else {
            **p.groupby("visitor_type")["arrivals"].sum().to_dict(), "Total": p["arrivals"].sum(),
            "by_country": p[p["visitor_type"] == "International"].set_index("country")["arrivals"], "months": 12}
    named = intl[~intl.index.str.startswith("Other") & ~intl.index.str.contains(r"\(all\)")]
    named = named.sort_values(ascending=False)
    dom, itl = int(t.get("Domestic", 0)), int(t.get("International", 0))

    def g(cur_v, key):
        return (cur_v / prev[key] - 1) * 100 if prev and prev.get(key) else None

    fastest = None
    if prev is not None and len(named):
        pc = prev["by_country"].reindex(named.index)
        gr = ((named / pc - 1) * 100)[pc >= 5000].dropna()
        if len(gr):
            fastest = (gr.idxmax(), gr.max())
    return {
        "year": year, "months": n, "period": f"{year}" if n == 12 else f"Jan-{MONTH_NAMES[n - 1]} {year}",
        "total": dom + itl, "domestic": dom, "international": itl,
        "total_growth": g(dom + itl, "Total"), "domestic_growth": g(dom, "Domestic"),
        "international_growth": g(itl, "International"),
        "international_share": itl / (dom + itl) * 100 if dom + itl else 0,
        "top_market": named.index[0] if len(named) else "-", "top_market_arrivals": int(named.iloc[0]) if len(named) else 0,
        "top_market_share": named.iloc[0] / itl * 100 if len(named) and itl else 0,
        "peak_month": peak, "markets": int((intl > 0).sum()), "fastest": fastest,
    }


def markets_by_year(monthly: pd.DataFrame, annual: pd.DataFrame) -> pd.DataFrame:
    """International arrivals by country and year (full-year reports + current year to date)."""
    parts = []
    yc = yearly_combined(monthly, annual)
    for y, row in yc.iterrows():
        if row["Basis"] == "Annual report":
            d = annual[(annual["year"] == y) & (annual["months_covered"] == 12) &
                       (annual["visitor_type"] == "International")][["country", "region", "arrivals"]]
        else:
            d = monthly[(monthly["year"] == y) & (monthly["visitor_type"] == "International")] \
                .groupby(["country", "region"], as_index=False)["arrivals"].sum()
        parts.append(d.assign(year=y, label=str(y) if row["Months"] == 12 else f"{y} {row['Basis']}"))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
