"""
Parser for Google Trends CSV exports (trends.google.com -> Explore -> download).

Supported files (new export format; the older format with a "Category: ..." first line also works):
  time_series_<GEO>_<start>-<hhmm>_<end>-<hhmm>.csv               "Time"/"Week"/"Month", "<keyword>"
  by_region_<GEO>_...csv                                          "Region", "<keyword>"
  searched_with_top-searches_queries_<GEO>_...csv                "query", "search interest", "increase percent"
  searched_with_rising-searches_queries_<GEO>_...csv             (same columns; list type taken from file name)

Google Trends values are RELATIVE (0-100): 100 = the peak within the chosen time range and place.
Every export is therefore stored as its own snapshot (start_date, end_date); exports are never mixed.
"""
from __future__ import annotations

import io
import re
from datetime import date

import pandas as pd

import config

FILE_RE = re.compile(r"_(?P<geo>[A-Z]{2})_(?P<start>\d{8})-\d{4}_(?P<end>\d{8})-\d{4}")


class TrendsParseError(ValueError):
    pass


def _read(content: bytes) -> pd.DataFrame:
    """Read the CSV, skipping the 'Category: ...' preamble of the classic export format."""
    text = content.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    start = 0
    for i, ln in enumerate(lines[:6]):
        low = ln.lower()
        if any(low.startswith(h) for h in ('"time"', "time,", '"week"', "week,", '"month"', "month,", '"day"',
                                            "day,", '"region"', "region,", '"query"', "query,")):
            start = i
            break
    return pd.read_csv(io.StringIO("\n".join(lines[start:])))


def _num(v) -> float:
    if pd.isna(v):
        return float("nan")
    s = str(v).strip().replace(",", "")
    return 0.5 if s == "<1" else float(s)


def kind_of(content: bytes) -> str | None:
    """'time_series' | 'region' | 'queries' | None (not a Google Trends export)."""
    try:
        df = _read(content)
    except Exception:  # noqa: BLE001
        return None
    cols = [str(c).strip().lower() for c in df.columns]
    if len(cols) >= 2 and cols[0] in ("time", "week", "month", "day"):
        return "time_series"
    if len(cols) >= 2 and cols[0] == "region":
        return "region"
    if cols[:2] == ["query", "search interest"]:
        return "queries"
    if cols[0] in ("top", "rising"):          # classic related-queries layout is not supported
        return None
    return None


def _meta(filename: str) -> dict:
    m = FILE_RE.search(filename)
    if m:
        s, e = m.group("start"), m.group("end")
        return {"geo": m.group("geo"), "start_date": f"{s[:4]}-{s[4:6]}-{s[6:]}",
                "end_date": f"{e[:4]}-{e[4:6]}-{e[6:]}"}
    return {"geo": "MY", "start_date": None, "end_date": date.today().isoformat()}


def parse(content: bytes, filename: str) -> tuple[str, pd.DataFrame, list[str]]:
    """Return (table name, rows, validation notes)."""
    kind = kind_of(content)
    if kind is None:
        raise TrendsParseError("Not a Google Trends export (expected Time/Region/query columns).")
    df = _read(content)
    meta = _meta(filename)
    notes = [f"Google Trends {kind.replace('_', ' ')} export, geo={meta['geo']}, "
             f"{meta['start_date'] or '?'} to {meta['end_date']}"]

    if kind == "time_series":
        keyword = str(df.columns[1]).split(":")[0].strip()
        out = pd.DataFrame({"period": pd.to_datetime(df.iloc[:, 0], errors="coerce"),
                            "interest": df.iloc[:, 1].map(_num)})
        bad = out["period"].isna() | out["interest"].isna()
        out = out[~bad]
        if meta["start_date"] is None:
            meta["start_date"] = out["period"].min().date().isoformat()
        end = pd.Timestamp(meta["end_date"])
        # A period is partial when the export ended before that period was complete
        step = out["period"].diff().median() if len(out) > 1 else pd.Timedelta(days=30)
        begin = pd.Timestamp(meta["start_date"])
        out["partial"] = (((out["period"] + step) > end + pd.Timedelta(days=1)) |
                          (out["period"] < begin - pd.Timedelta(days=1))).astype(int)
        out["period"] = out["period"].dt.strftime("%Y-%m-%d")
        out["keyword"] = keyword
        notes.append(f"{len(out)} periods ({'monthly' if step > pd.Timedelta(days=20) else 'weekly'}), "
                     f"{int(out['partial'].sum())} partial, {int(bad.sum())} rejected")
        notes.append("check: values within 0-100 " + ("OK" if out["interest"].between(0, 100).all() else "MISMATCH"))
        notes.append("check: peak value is 100 " + ("OK" if out["interest"].max() == 100 else
                                                    f"MISMATCH (max {out['interest'].max()})"))
        gaps = pd.to_datetime(out["period"]).diff().dropna()
        notes.append("check: no missing periods " + ("OK" if (gaps <= step * 1.5).all() else "MISMATCH"))
        table = "search_interest"
    elif kind == "region":
        keyword = str(df.columns[1]).split(":")[0].strip()
        out = pd.DataFrame({"region": df.iloc[:, 0].astype(str).str.strip(),
                            "interest": df.iloc[:, 1].map(_num)}).dropna()
        out["keyword"] = keyword
        notes.append(f"{len(out)} regions")
        notes.append("check: peak value is 100 " + ("OK" if out["interest"].max() == 100 else "MISMATCH"))
        table = "search_regions"
    else:
        keyword = config.GTRENDS_KEYWORD
        name = filename.lower()
        if "rising" in name:
            list_type = "rising"
        elif "top" in name:
            list_type = "top"
        else:   # top lists are sorted by interest, rising lists by growth
            list_type = "top" if df["search interest"].is_monotonic_decreasing else "rising"
        pct = df["increase percent"].astype(str).str.strip()
        out = pd.DataFrame({
            "query": df["query"].astype(str).str.strip().str.lower(),
            "rank": range(1, len(df) + 1),
            "interest": df["search interest"].map(_num),
            "breakout": pct.str.lower().eq("breakout").astype(int),
            "change_pct": pct.str.replace("%", "", regex=False).str.replace(",", "", regex=False)
                             .where(~pct.str.lower().eq("breakout")).map(_num),
        })
        out["list_type"], out["keyword"] = list_type, keyword
        out = out.drop_duplicates("query")
        notes.append(f"{len(out)} {list_type} queries ({int(out['breakout'].sum())} breakout)")
        notes.append("check: interest within 0-100 " + ("OK" if out["interest"].between(0, 100).all() else "MISMATCH"))
        table = "search_queries"

    out["geo"], out["start_date"], out["end_date"] = meta["geo"], meta["start_date"], meta["end_date"]
    return table, out, notes
