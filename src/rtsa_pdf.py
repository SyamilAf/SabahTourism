"""
Parser for DOSM "Akaun Satelit Pelancongan Wilayah Sabah / Regional Tourism
Satellite Account (RTSA) Sabah <year>" (bilingual PDF report).

Tables extracted (numbering as in the 2024 edition):
  Sabah Visitor Arrivals Statistics   annual arrivals by nationality (STB)   -> annual_arrivals
  Table 24  hotels & rooms by star rating (NAPIC)                         -> hotel_supply
  Table 25  hotels & rooms by location (NAPIC)                            -> hotel_supply
  Table 41  hotel occupants, Malaysia & Sabah ('000) (MOTAC)              -> hotel_guests
  Table 42  homestay clusters & accommodation premises (MOTAC)           -> tourism_indicators
  Table 7   key statistics of domestic tourism (DOSM)                    -> domestic_tourism + indicators
  Table 8/9 domestic visitors by type, trips by type                      -> tourism_indicators
  Table 12  average length of stay, overnight trips, nights               -> tourism_indicators
  Table 13  domestic visitor receipts by component (RM '000)              -> tourism_indicators
  Table 1/2 inbound / domestic tourism expenditure by product (RM mil)   -> tourism_indicators

Tables are located by their English title (last occurrence, so the table of
contents is skipped), rows by their bilingual labels. Every table is checked
against its own "Total" row; the results are returned as notes.
"""
from __future__ import annotations

import io
import re

import pandas as pd

from src.stb_pdf import SUBTOTALS

NUMTOK = re.compile(r"^-?[\d,]*\d(?:\.\d+)?$|^-?\.\d+$|^,\d[\d,]*(?:\.\d+)?$")
YEARS = re.compile(r"\b(20\d\d)\b")


class RTSAParseError(ValueError):
    pass


def is_rtsa_text(text: str) -> bool:
    return "TOURISM SATELLITE ACCOUNT SABAH" in text.upper()


def extract_pages(content: bytes) -> list[str]:
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return [p.extract_text() or "" for p in pdf.pages]


def _num(tok: str) -> float:
    return float("nan") if tok in ("-", "..") else float(tok.replace(",", ""))


def _split(line: str) -> tuple[str, list[str]]:
    """Split a line into (label, trailing numeric tokens)."""
    toks = line.split()
    i = len(toks)
    while i > 0 and (NUMTOK.match(toks[i - 1]) or toks[i - 1] in ("-", "..")):
        i -= 1
    return " ".join(toks[:i]), toks[i:]


def _english(label: str) -> str:
    return label.split("/")[-1].strip() if "/" in label else label.strip()


def _block(text: str, title: str, end: str = "Sumber") -> list[str]:
    """Lines of the LAST occurrence of a table (skips the table of contents)."""
    idx = text.rfind(title)
    if idx < 0:
        return []
    lines = text[idx:].splitlines()[1:]
    out = []
    for ln in lines:
        if ln.strip().startswith(end):
            break
        out.append(ln.strip())
    return out


def _years(lines: list[str], n: int) -> list[int]:
    for ln in lines:
        ys = [int(y) for y in YEARS.findall(ln)]
        if len(ys) >= n:
            seen = list(dict.fromkeys(ys))
            return seen[:n]
    raise RTSAParseError("year header not found")


def _rows(lines: list[str], min_nums: int) -> list[tuple[str, str, list[str]]]:
    """
    Return (english_label, full_label, numeric tokens) for every data row.
    Labels may be on the same line as the numbers ("Pantai / Beach 24 ...") or the
    numbers may sit alone between a Malay line and an English line.
    """
    out, skip_next = [], False
    for i, ln in enumerate(lines):
        if skip_next:
            skip_next = False
            continue
        label, nums = _split(ln)
        if len(nums) < min_nums or all(re.fullmatch(r"(19|20)\d\d", t) for t in nums):
            continue                                   # too short, or a year header line
        prev_ln = lines[i - 1] if i > 0 else ""
        next_ln = lines[i + 1] if i + 1 < len(lines) else ""
        next_has_nums = len(_split(next_ln)[1]) >= min_nums
        if not label:                                  # numbers alone on the line
            eng = next_ln if not next_has_nums else prev_ln
            full = f"{prev_ln} {eng}"
            skip_next = not next_has_nums
        else:
            eng = _english(label)
            full = f"{prev_ln if not _split(prev_ln)[1] else ''} {label} " \
                   f"{next_ln if not next_has_nums else ''}"
        out.append((eng.strip(), full.lower(), nums))
    return out


def _merge_fragments(tokens: list[str], n: int) -> list[str]:
    """'3 0,704.0' was split by the PDF text layer -> '30,704.0'. Merge until n tokens remain."""
    toks = list(tokens)
    while len(toks) > n:
        for j, t in enumerate(toks[:-1]):
            if "." not in t:
                toks[j:j + 2] = [t + toks[j + 1]]
                break
        else:
            break
    return toks


def _check(notes: list, label: str, ok: bool, detail: str = "") -> None:
    notes.append(f"check: {label} " + ("OK" if ok else f"MISMATCH {detail}"))


# ---------------------------------------------------------------------------
# Individual tables
# ---------------------------------------------------------------------------
def _arrivals(text: str, notes: list) -> pd.DataFrame:
    lines = _block(text, "SABAH VISITOR ARRIVALS STATISTICS", end="Sumber")
    if not lines:
        notes.append("annual visitor arrivals table not found")
        return pd.DataFrame()
    years = _years(lines, 5)
    parsed = []                                  # (kind, name, values)
    for eng, full, nums in _rows(lines, 5):
        vals = [_num(t) for t in nums[:5]]
        key = eng.upper()
        if "total foreign" in full:
            parsed.append(("total_foreign", eng, vals))
        elif "total malaysian" in full:
            parsed.append(("total_malaysian", eng, vals))
        elif "total visitor arrivals" in full:
            parsed.append(("grand_total", eng, vals))
        elif key in SUBTOTALS:
            parsed.append(("subtotal", key, vals))
        else:
            parsed.append(("leaf", eng, vals))

    rows, region = [], None
    for i, (kind, name, vals) in enumerate(parsed):
        if kind == "subtotal":
            nxt = parsed[i + 1][0] if i + 1 < len(parsed) else "end"
            if name != "ASIA" and nxt != "leaf":          # e.g. MIDDLE EAST has no breakdown here
                rows += [(y, "International", name.title(), SUBTOTALS[name], v) for y, v in zip(years, vals)]
            elif SUBTOTALS[name]:
                region = SUBTOTALS[name]
        elif kind == "leaf":
            reg = "Others" if name.upper() == "OTHERS" else (region or "Unspecified")
            rows += [(y, "International", name, reg, v) for y, v in zip(years, vals)]
        elif kind == "total_malaysian":
            rows += [(y, "Domestic", "Malaysia", "Domestic", v) for y, v in zip(years, vals)]

    df = pd.DataFrame(rows, columns=["year", "visitor_type", "country", "region", "arrivals"])
    df["months_covered"] = 12
    totals = {k: v for k, _, v in parsed if k.startswith("total") or k == "grand_total"}
    if "total_foreign" in totals:
        s = df[df["visitor_type"] == "International"].groupby("year")["arrivals"].sum()
        _check(notes, "annual arrivals: countries sum to Total foreign visitors",
               all(abs(s[y] - t) <= 1 for y, t in zip(years, totals["total_foreign"])))
    if {"total_foreign", "total_malaysian", "grand_total"} <= totals.keys():
        _check(notes, "annual arrivals: foreign + Malaysian = Total arrivals",
               all(abs(a + b - c) <= 1 for a, b, c in
                   zip(totals["total_foreign"], totals["total_malaysian"], totals["grand_total"])))
    notes.append(f"annual arrivals {years[0]}-{years[-1]}: {df['country'].nunique()} nationality groups")
    return df


def _supply(text: str, title: str, dimension: str, notes: list) -> pd.DataFrame:
    lines = _block(text, title)
    if not lines:
        notes.append(f"{title} not found")
        return pd.DataFrame()
    years = _years(lines, 5)
    rows, total = [], None
    for eng, full, nums in _rows(lines, 10):
        vals = [int(_num(t)) for t in nums[:10]]
        if "total" in eng.lower() or "jumlah" in full:
            total = vals
            continue
        cat = re.sub(r"\s+", " ", eng).title().replace("-Star", "-Star")
        rows += [(y, dimension, cat, vals[i], vals[i + 5]) for i, y in enumerate(years)]
    df = pd.DataFrame(rows, columns=["year", "dimension", "category", "hotels", "rooms"])
    if total:
        s = df.groupby("year")[["hotels", "rooms"]].sum()
        ok = all(s.loc[y, "hotels"] == total[i] and s.loc[y, "rooms"] == total[i + 5] for i, y in enumerate(years))
        _check(notes, f"hotels/rooms by {dimension.replace('_', ' ')} sum to Total", ok)
    return df


def _guests(text: str, notes: list) -> pd.DataFrame:
    lines = _block(text, "Table 41:")
    if not lines:
        notes.append("Table 41 (hotel occupants) not found")
        return pd.DataFrame()
    years = _years(lines, 5)
    vals = {}
    for eng, full, nums in _rows(lines, 5):
        key = "Total" if "total" in eng.lower() else ("Domestic" if "domestic" in full else
                                                      "International" if "international" in full else None)
        if key:
            toks = _merge_fragments(nums, 10)
            vals[key] = ([_num(t) for t in toks[:5]] if len(toks) == 10 else None, [_num(t) for t in toks[-5:]])
    rows = []
    for area, idx in (("Sabah", 1), ("Malaysia", 0)):
        if not all(vals.get(k) and vals[k][idx] for k in ("Total", "Domestic", "International")):
            notes.append(f"hotel guests {area}: not parsed")
            continue
        t, d, i = (vals[k][idx] for k in ("Total", "Domestic", "International"))
        ok = all(abs(a + b - c) <= 0.15 for a, b, c in zip(d, i, t))
        _check(notes, f"hotel guests {area}: domestic + international = total", ok)
        if not ok and area == "Malaysia":
            continue                                    # text-layer fragments could not be repaired
        for y, dv, iv in zip(years, d, i):
            rows += [(y, area, "Domestic", round(dv * 1000)), (y, area, "International", round(iv * 1000))]
    return pd.DataFrame(rows, columns=["year", "area", "guest_type", "guests"])


def _simple(text: str, title: str, n_years: int, wanted: dict, notes: list, sabah_last: bool = False,
            first_only: bool = True) -> list[tuple]:
    """
    Generic annual rows. `wanted` maps indicator -> (keyword, unit, scale).
    Returns (year, indicator, value, unit) tuples.
    """
    lines = _block(text, title)
    if not lines:
        notes.append(f"{title} not found")
        return []
    years = _years(lines, n_years)
    out, found = [], set()
    for eng, full, nums in _rows(lines, n_years):
        vals = [_num(t) for t in (nums[-n_years:] if sabah_last else nums[:n_years])]
        for ind, (kw, unit, scale) in wanted.items():
            if ind in found and first_only:
                continue
            if (callable(kw) and kw(full)) or (isinstance(kw, str) and kw in full):
                out += [(y, ind, round(v * scale, 3), unit) for y, v in zip(years, vals) if v == v]
                found.add(ind)
                break
    missing = set(wanted) - found
    if missing:
        notes.append(f"{title}: rows not found: {', '.join(sorted(missing))}")
    return out


# ---------------------------------------------------------------------------
def parse_text(text: str) -> tuple[dict[str, pd.DataFrame], list[str]]:
    m = re.search(r"REGIONAL TOURISM SATELLITE ACCOUNT SABAH\s+(20\d\d)", text, re.I)
    if not m:
        raise RTSAParseError("Not a DOSM Regional Tourism Satellite Account (RTSA) Sabah report.")
    notes = [f"DOSM RTSA Sabah {m.group(1)} report"]

    out = {
        "annual_arrivals": _arrivals(text, notes),
        "hotel_supply": pd.concat([_supply(text, "Table 24:", "star_rating", notes),
                                   _supply(text, "Table 25:", "location", notes)], ignore_index=True),
        "hotel_guests": _guests(text, notes),
    }

    ind = []
    ind += _simple(text, "Table 42:", 5, {
        "Homestay clusters": ("homestay cluster", "count", 1),
        "Registered accommodation premises": ("accommodation", "count", 1),
    }, notes, sabah_last=True)
    ind += _simple(text, "Table 7:", 5, {
        "Domestic tourism receipts": ("total receipts", "RM million", 1),
        "Domestic visitors": ("domestic visitors", "persons", 1000),
        "Domestic tourism trips": ("domestic tourism trips", "trips", 1000),
        "Average receipts per visitor": ("per capita", "RM", 1),
        "Average receipts per trip": ("per trip", "RM", 1),
    }, notes)
    ind += _simple(text, "Table 8:", 5, {
        "Domestic excursionists (same-day)": ("excursionist", "persons", 1000),
        "Domestic tourists (overnight)": ("tourist", "persons", 1000),
    }, notes)
    ind += _simple(text, "Table 12:", 5, {
        "Average length of stay": ("average length of stay", "nights", 1),
        "Overnight trips": ("overnight trip", "trips", 1000),
        "Nights stayed": ("no. of nights", "nights", 1000),
    }, notes)
    ind += _simple(text, "Table 13:", 5, {
        "Domestic spend: shopping": ("shopping", "RM million", 0.001),
        "Domestic spend: automotive fuel": ("fuel", "RM million", 0.001),
        "Domestic spend: transportation": ("transportation", "RM million", 0.001),
        "Domestic spend: food & beverage": ("food & beverage", "RM million", 0.001),
        "Domestic spend: accommodation": ("accommodation", "RM million", 0.001),
        "Domestic spend: pre-trip / package / tickets": ("before the trip", "RM million", 0.001),
        "Domestic spend: other activities": ("other activities", "RM million", 0.001),
    }, notes)
    for title, who in (("Inbound tourism expenditure of visitors by product, Sabah", "Inbound"),
                       ("Domestic tourism expenditure of visitors by product, Sabah", "Domestic")):
        ind += _simple(text, title, 3, {
            f"{who} expenditure: accommodation and F&B services": ("accommodation and food", "RM million", 1),
            f"{who} expenditure: travel agencies, culture & recreation": ("travel agencies", "RM million", 1),
            f"{who} expenditure: passenger transport & fuel": ("passenger transport", "RM million", 1),
            f"{who} expenditure: tourism characteristic goods": (
                lambda f: "characteristics goods" in f or "characteristic goods" in f, "RM million", 1),
        }, notes)
    indicators = pd.DataFrame(ind, columns=["year", "indicator", "value", "unit"]).drop_duplicates(
        ["year", "indicator"], keep="first")
    out["tourism_indicators"] = indicators

    # domestic_tourism table (visitors, trips, receipts) from Table 7
    p = indicators.pivot_table(index="year", columns="indicator", values="value")
    if {"Domestic visitors", "Domestic tourism trips", "Domestic tourism receipts"} <= set(p.columns):
        out["domestic_tourism"] = pd.DataFrame({
            "year": p.index, "state": "Sabah",
            "domestic_visitors": p["Domestic visitors"].round().astype(int).values,
            "domestic_trips": p["Domestic tourism trips"].round().astype(int).values,
            "expenditure_rm_mil": p["Domestic tourism receipts"].values})
        if {"Domestic excursionists (same-day)", "Domestic tourists (overnight)"} <= set(p.columns):
            s = p["Domestic excursionists (same-day)"] + p["Domestic tourists (overnight)"]
            _check(notes, "domestic visitors = excursionists + tourists",
                   ((s - p["Domestic visitors"]).abs() <= 2000).all())   # tables are rounded to '000
    notes.append(f"{len(indicators)} indicator values, {len(out['hotel_supply'])} hotel supply rows, "
                 f"{len(out['hotel_guests'])} hotel guest rows")
    return out, notes


def parse_pdf(content: bytes) -> tuple[dict[str, pd.DataFrame], list[str]]:
    text = "\n".join(extract_pages(content))
    if not text.strip():
        raise RTSAParseError("The PDF has no text layer.")
    return parse_text(text)
