"""
Data cleaning, validation and transformation.

Every collector (API, web page, uploaded file) produces a raw DataFrame
in whatever shape the source publishes. `clean_arrivals()` turns any of the
supported shapes into one standard long table:

    period | year | month | visitor_type | country | region | arrivals

Supported input shapes
----------------------
1. Long     : columns like year, month (or date/period), country/nationality, arrivals
2. Wide     : one row per country, one column per month (Jan..Dec) + a year column
3. Summary  : year, month, domestic, international  (no nationality breakdown)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

# Spelling variants seen in Malaysian tourism publications -> standard name
COUNTRY_ALIASES = {
    "korea": "South Korea", "korea, republic of": "South Korea", "republic of korea": "South Korea",
    "s. korea": "South Korea", "south korea": "South Korea",
    "prc": "China", "china": "China", "people's republic of china": "China", "mainland china": "China",
    "brunei": "Brunei", "brunei darussalam": "Brunei",
    "philippines": "Philippines", "the philippines": "Philippines",
    "uk": "United Kingdom", "united kingdom": "United Kingdom", "great britain": "United Kingdom",
    "usa": "United States", "us": "United States", "u.s.a.": "United States",
    "united states": "United States", "united states of america": "United States",
    "u.s.a": "United States", "u.s.a.": "United States", "uae": "UAE", "u.a.e": "UAE",
    "taiwan (pr. of china)": "Taiwan", "viet nam": "Vietnam", "united states america": "United States",
    "united kingdom & ireland": "UK & Ireland", "middle east": "Middle East (all)", "uk & ireland": "UK & Ireland",
    "hong kong": "Hong Kong", "hong kong sar": "Hong Kong", "hk": "Hong Kong",
    "taiwan": "Taiwan", "chinese taipei": "Taiwan",
    "malaysia": "Malaysia", "malaysian": "Malaysia", "domestic": "Malaysia", "local": "Malaysia",
    "others": "Others", "other": "Others", "other countries": "Others", "lain-lain": "Others",
}

REGIONS = {
    "Malaysia": "Domestic",
    "China": "East Asia", "South Korea": "East Asia", "Japan": "East Asia", "Taiwan": "East Asia",
    "Hong Kong": "East Asia",
    "Brunei": "ASEAN", "Philippines": "ASEAN", "Singapore": "ASEAN", "Indonesia": "ASEAN",
    "Thailand": "ASEAN", "Vietnam": "ASEAN",
    "Australia": "Oceania", "New Zealand": "Oceania",
    "United Kingdom": "Europe", "Germany": "Europe", "France": "Europe", "Netherlands": "Europe",
    "United States": "Americas", "Canada": "Americas",
    "India": "South Asia", "UK & Ireland": "Europe",
    "International (unspecified)": "Unspecified",
}

TOTAL_ROW = re.compile(r"^(grand\s*)?(total|jumlah|sum)\b", re.I)


@dataclass
class CleaningReport:
    rows_in: int = 0
    rows_out: int = 0
    rejected: list = field(default_factory=list)   # (row description, reason)
    notes: list = field(default_factory=list)

    @property
    def rows_rejected(self) -> int:
        return len(self.rejected)

    def summary(self) -> str:
        parts = [f"{self.rows_in} rows read, {self.rows_out} valid, {self.rows_rejected} rejected"]
        parts += self.notes
        return "; ".join(parts)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _norm_col(c) -> str:
    c = str(c).strip().lower()
    c = re.sub(r"[^a-z0-9]+", "_", c).strip("_")
    return c


def _to_number(v):
    if pd.isna(v):
        return np.nan
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = str(v).strip().replace(",", "").replace(" ", "")
    if s in ("", "-", "--", "n/a", "na", "N/A"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def _month_from(v):
    if pd.isna(v):
        return np.nan
    if isinstance(v, (int, float, np.integer, np.floating)):
        return int(v) if 1 <= int(v) <= 12 else np.nan
    s = str(v).strip().lower()[:3]
    if s.isdigit():
        n = int(s)
        return n if 1 <= n <= 12 else np.nan
    return MONTHS.get(s, np.nan)


def standardise_country(name) -> str | None:
    if pd.isna(name):
        return None
    s = re.sub(r"\s+", " ", str(name)).strip()
    if not s:
        return None
    if s.lower() in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[s.lower()]
    # Title-case ALL-CAPS / lower-case names, but keep short acronyms (e.g. 'UAE')
    return s.title() if s.islower() or (s.isupper() and len(s) > 4) else s


def _find(cols, *candidates):
    for c in candidates:
        if c in cols:
            return c
    for c in cols:
        for cand in candidates:
            if cand in c:
                return c
    return None


# ---------------------------------------------------------------------------
# Shape detection and reshaping
# ---------------------------------------------------------------------------
def _reshape(raw: pd.DataFrame, default_year: int | None, report: CleaningReport) -> pd.DataFrame:
    df = raw.copy()
    df.columns = [_norm_col(c) for c in df.columns]
    cols = list(df.columns)
    full_names = {"january", "february", "march", "april", "june", "july", "august", "september",
                  "october", "november", "december", "sept"}
    month_cols = [c for c in cols if c in MONTHS or c in full_names]

    country_col = _find(cols, "country", "nationality", "market", "negara")
    arrivals_col = _find(cols, "arrivals", "visitor_arrivals", "visitors", "tourists", "value", "count")
    date_col = _find(cols, "period", "date")
    year_col = _find(cols, "year", "tahun")
    month_col = _find(cols, "month", "bulan")
    dom_col = _find(cols, "domestic", "domestik")
    int_col = _find(cols, "international", "foreign", "antarabangsa")

    # --- Shape 2: wide, one column per month -----------------------------------
    if country_col and len(month_cols) >= 3:
        report.notes.append("wide month-column format detected")
        id_vars = [country_col] + ([year_col] if year_col else [])
        long = df.melt(id_vars=id_vars, value_vars=month_cols, var_name="month", value_name="arrivals")
        long["month"] = long["month"].map(lambda m: MONTHS[m[:3]])
        long["year"] = long[year_col] if year_col else default_year
        long = long.rename(columns={country_col: "country"})
        return long[["year", "month", "country", "arrivals"]]

    # --- Shape 3: summary, domestic / international columns --------------------
    if dom_col and int_col and not country_col:
        report.notes.append("domestic/international summary format detected")
        base = df.copy()
        if date_col:
            d = pd.to_datetime(base[date_col], errors="coerce")
            base["year"], base["month"] = d.dt.year, d.dt.month
        else:
            base["year"] = base[year_col] if year_col else default_year
            base["month"] = base[month_col] if month_col else np.nan
        dom = base[["year", "month", dom_col]].rename(columns={dom_col: "arrivals"}).assign(country="Malaysia")
        intl = base[["year", "month", int_col]].rename(columns={int_col: "arrivals"}).assign(
            country="International (unspecified)")
        return pd.concat([dom, intl], ignore_index=True)

    # --- Shape 1: long ---------------------------------------------------------
    if country_col and arrivals_col:
        out = pd.DataFrame({"country": df[country_col], "arrivals": df[arrivals_col]})
        if date_col:
            d = pd.to_datetime(df[date_col], errors="coerce")
            out["year"], out["month"] = d.dt.year, d.dt.month
        else:
            out["year"] = df[year_col] if year_col else default_year
            out["month"] = df[month_col] if month_col else np.nan
        vt_col = _find(cols, "visitor_type", "type", "category")
        if vt_col:
            out["visitor_type"] = df[vt_col]
        if "region" in cols:
            out["region"] = df["region"]
        return out

    raise ValueError(
        "Unrecognised file layout. Expected columns such as "
        "[year, month, country, arrivals] or [country, Jan..Dec] or [year, month, domestic, international]. "
        f"Found: {list(raw.columns)}"
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def clean_arrivals(raw: pd.DataFrame, default_year: int | None = None,
                   latest_allowed: pd.Timestamp | None = None) -> tuple[pd.DataFrame, CleaningReport]:
    """Validate and standardise raw arrival data. Returns (clean_df, report)."""
    report = CleaningReport(rows_in=len(raw))
    latest_allowed = latest_allowed or pd.Timestamp.today().normalize()

    df = _reshape(raw, default_year, report)

    # 1. Drop subtotal / total rows (they would double count)
    is_total = df["country"].astype(str).str.strip().str.match(TOTAL_ROW)
    if is_total.any():
        report.notes.append(f"{int(is_total.sum())} total/subtotal rows removed")
    df = df[~is_total].copy()

    # 2. Type conversion
    df["country"] = df["country"].map(standardise_country)
    df["year"] = df["year"].map(_to_number)
    df["month"] = df["month"].map(_month_from)
    df["arrivals"] = df["arrivals"].map(_to_number)

    # 3. Validation rules -> rejected rows are recorded with a reason
    rules = [
        (df["country"].isna(), "missing country"),
        (df["year"].isna() | ~df["year"].between(1990, 2100), "invalid or missing year"),
        (df["month"].isna(), "invalid or missing month"),
        (df["arrivals"].isna(), "missing / non-numeric arrivals"),
        (df["arrivals"] < 0, "negative arrivals"),
    ]
    bad = pd.Series(False, index=df.index)
    for mask, reason in rules:
        new_bad = mask.fillna(False) & ~bad
        for idx in df.index[new_bad]:
            report.rejected.append((df.loc[idx].to_dict(), reason))
        bad |= mask.fillna(False)
    df = df[~bad].copy()

    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df["arrivals"] = df["arrivals"].round().astype(int)
    df["period"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=1))

    future = df["period"] > latest_allowed
    for idx in df.index[future]:
        report.rejected.append((df.loc[idx].to_dict(), "period is in the future"))
    df = df[~future].copy()

    # 4. Visitor type: explicit column if present, else inferred from country
    inferred = np.where(df["country"].eq("Malaysia"), "Domestic", "International")
    if "visitor_type" in df.columns:
        vt = df["visitor_type"].astype(str).str.strip().str.lower()
        df["visitor_type"] = np.select(
            [vt.str.startswith("dom"), vt.str.startswith(("int", "for"))],
            ["Domestic", "International"], default=inferred)
    else:
        df["visitor_type"] = inferred

    # 5. Region enrichment (keep the region given by the source, e.g. STB PDF sections)
    mapped = df["country"].map(REGIONS).fillna("Other")
    df["region"] = df["region"].fillna(mapped) if "region" in df.columns else mapped

    # 6. Remove duplicates inside the batch (keep the last occurrence = latest revision)
    key = ["period", "visitor_type", "country"]
    dups = df.duplicated(key, keep="last")
    if dups.any():
        report.notes.append(f"{int(dups.sum())} duplicate rows in batch removed")
    df = df[~dups]

    df["period"] = df["period"].dt.strftime("%Y-%m-%d")
    df = df[["period", "year", "month", "visitor_type", "country", "region", "arrivals"]]
    df = df.sort_values(key).reset_index(drop=True)
    report.rows_out = len(df)
    return df, report


def clean_domestic(raw: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
    """Standardise DOSM domestic tourism (annual, by state) and keep Sabah only."""
    report = CleaningReport(rows_in=len(raw))
    df = raw.copy()
    df.columns = [_norm_col(c) for c in df.columns]
    cols = list(df.columns)

    year_col = _find(cols, "year", "date", "tahun")
    state_col = _find(cols, "state", "negeri")
    if not year_col:
        raise ValueError(f"Domestic tourism data needs a year/date column. Found: {list(raw.columns)}")

    out = pd.DataFrame()
    y = df[year_col]
    out["year"] = pd.to_datetime(y, errors="coerce").dt.year if year_col == "date" else y.map(_to_number)
    out["state"] = df[state_col].astype(str).str.strip().str.title() if state_col else "Sabah"
    out["domestic_visitors"] = df[_find(cols, "visitors")].map(_to_number) if _find(cols, "visitors") else np.nan
    out["domestic_trips"] = df[_find(cols, "trips")].map(_to_number) if _find(cols, "trips") else np.nan
    exp_col = _find(cols, "expenditure", "spending")
    out["expenditure_rm_mil"] = df[exp_col].map(_to_number) if exp_col else np.nan

    out = out[out["state"].eq("Sabah")]
    bad = out["year"].isna()
    for idx in out.index[bad]:
        report.rejected.append((out.loc[idx].to_dict(), "invalid year"))
    out = out[~bad].copy()
    out["year"] = out["year"].astype(int)
    for c in ("domestic_visitors", "domestic_trips"):
        out[c] = out[c].round().astype("Int64")
    out = out.drop_duplicates(["year", "state"], keep="last").sort_values("year").reset_index(drop=True)
    out = out.astype(object).where(out.notna(), None)
    report.rows_out = len(out)
    return out, report
