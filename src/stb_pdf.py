"""
Parser for the Sabah Tourism Board PDF
"Sabah : Visitor Arrivals By Nationality <year>" (e.g. visitor-jan-aug-2026_gross.pdf).

Layout of each text line:
    <Nationality> <Jan> <Feb> ... <last published month> <Total> <prev-year cols...> <growth cols...>

* Region rows (ASIA, SOUTHEAST ASIA, Middle East, EUROPE, ...) are SUBTOTALS: they
  are used to tag the region of the countries below them and for validation,
  but never stored (storing them would double count).
* "Total Malaysian" = domestic visitors, stored as country 'Malaysia'.
* "Total International" and "GRAND TOTAL" are used only for validation.
* Months after the last published month appear as 0 / blank and are ignored.
* The previous-year comparison columns are kept as ANNUAL figures
  (df.attrs["annual"]): "Jan-Dec (a)" = previous full year, "Jan-Aug (a)" =
  previous year-to-date, used for like-for-like growth. Growth % is recomputed,
  not read.
"""
from __future__ import annotations

import io
import re

import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Subtotal rows -> region label given to the countries listed under them
SUBTOTALS = {
    "ASIA": None,                 # parent of the three Asian groups below
    "SOUTHEAST ASIA": "Southeast Asia",
    "NORTHEAST ASIA": "Northeast Asia",
    "OTHERS ASIA": "Other Asia",
    "MIDDLE EAST": "Middle East",
    "OCEANIA": "Oceania",
    "EUROPE": "Europe",
    "NORTH AMERICA": "North America",
    "SOUTH AMERICA": "South America",
    "AFRICA": "Africa",
}

NUM = r"(?:-?[\d,]+(?:\.\d+)?|N/A)"       # N/A = country not yet reported separately
LINE = re.compile(rf"^(?P<name>[A-Za-z][A-Za-z .&()'/-]*?)\s+(?P<nums>(?:{NUM}\s*)+)$")
TITLE = re.compile(r"Visitors?\s+Arrivals?\s+By\s+Nationality\s+(?P<year>\d{4})\s*(?P<p>P\b|\(Preliminary\))?", re.I)
HEADER_LAST = re.compile(r"Jan\s*-\s*(?P<m>[A-Za-z]{3})\s*\(a\)", re.I)


class STBParseError(ValueError):
    pass


def _tidy(text: str) -> str:
    """Fix text-layer quirks: 'GRAND TOTAL (GROSS)103,283' -> 'GRAND TOTAL (GROSS) 103,283'."""
    return re.sub(r"\)(?=[\d-])", ") ", text)


def is_stb_pdf_text(text: str) -> bool:
    return bool(TITLE.search(text)) and "Nationality" in text


def _nums(s: str) -> list[float]:
    return [float("nan") if x == "N/A" else float(x.replace(",", "")) for x in re.findall(NUM, s)]


def _z(v: float) -> float:
    return 0.0 if v != v else v          # NaN -> 0


def extract_text(content: bytes) -> str:
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def parse_text(text: str) -> tuple[pd.DataFrame, list[str]]:
    """Return (long dataframe, validation notes)."""
    text = _tidy(text)
    m = TITLE.search(text)
    if not m:
        raise STBParseError("Not a Sabah Tourism Board 'Visitor Arrivals By Nationality' report.")
    year = int(m.group("year"))
    notes = [f"STB report year {year}" + (" (preliminary figures)" if m.group("p") else "")]

    rows, totals, annual, prev_totals = [], {}, [], {}
    region = None
    n_months = None
    hm = HEADER_LAST.search(text)
    if hm and hm.group("m").title() in MONTHS:
        n_months = MONTHS.index(hm.group("m").title()) + 1

    lines = [ln.strip() for ln in text.splitlines()]
    # Fallback for the number of published months: non-zero months in the GRAND TOTAL row
    if n_months is None:
        for ln in lines:
            if ln.upper().startswith("GRAND TOTAL"):
                vals = _nums(ln.split(")", 1)[-1] if ")" in ln else ln)
                n_months = sum(1 for v in vals[:12] if v > 0) or None
    if n_months is None:
        raise STBParseError("Could not work out how many months are published in this report.")
    notes.append(f"months published: Jan-{MONTHS[n_months - 1]}")

    parsed = []
    for ln in lines:
        lm = LINE.match(ln)
        if not lm:
            continue
        name = re.sub(r"\s+", " ", lm.group("name")).strip()
        key = name.upper()
        if key in ("NATIONALITY",):
            continue
        vals = _nums(lm.group("nums"))
        if len(vals) >= n_months + 1:
            parsed.append((name, key, vals))

    def is_group(k: str) -> bool:
        return k in SUBTOTALS or k.startswith(("GRAND TOTAL", "TOTAL "))

    group, group_rows, children = None, {}, {}
    na_rows = []
    for idx, (name, key, vals) in enumerate(parsed):
        if any(v != v for v in vals[:n_months]):
            na_rows.append(name)
        months = [_z(v) for v in vals[:n_months]]
        # A region row with no countries listed under it (e.g. 'Middle East' in 2021-2022) is a leaf
        nxt = parsed[idx + 1][1] if idx + 1 < len(parsed) else "TOTAL "
        if key in SUBTOTALS and key != "ASIA" and is_group(nxt):
            key = "__LEAF__"
            name = name.title() if name.isupper() else name
        # previous-year comparison columns: [..., Total, Jan-X(a), X(b), Jan-Dec(a), growth(a), growth(b)]
        prev = (vals[-5], vals[-3]) if len(vals) >= n_months + 6 else None
        if prev and any(v != v for v in prev):
            prev = None

        if key.startswith("GRAND TOTAL") or key.startswith("TOTAL INTERNATIONAL"):
            totals[key.split(" (")[0]] = months
            if prev:
                prev_totals[key.split(" (")[0]] = prev
            continue
        if key.startswith("TOTAL MALAYSIAN"):
            totals["TOTAL MALAYSIAN"] = months
            for i, v in enumerate(months, start=1):
                rows.append((year, i, "Domestic", "Malaysia", "Domestic", int(v)))
            if prev:
                annual.append((year - 1, n_months, "Domestic", "Malaysia", "Domestic", int(prev[0])))
                annual.append((year - 1, 12, "Domestic", "Malaysia", "Domestic", int(prev[1])))
            continue
        if key in SUBTOTALS:
            totals[key] = months
            if SUBTOTALS[key]:
                region = SUBTOTALS[key]
                group = key
                group_rows[key], children[key] = months, [0.0] * n_months
            continue

        # leaf (country) row; its own Total column must equal the sum of its months
        row_total = _z(vals[n_months])
        if group and key != "OTHERS":
            children[group] = [a + b for a, b in zip(children[group], months)]
        if abs(sum(months) - row_total) > 1:
            notes.append(f"WARNING {name}: months sum {sum(months):,.0f} != row total {row_total:,.0f}")
        leaf_region = ("Others" if key == "OTHERS" else
                       SUBTOTALS.get(name.upper()) or region or "Unspecified")
        for i, v in enumerate(months, start=1):
            rows.append((year, i, "International", name, leaf_region, int(v)))
        if prev:
            annual.append((year - 1, n_months, "International", name, leaf_region, int(prev[0])))
            annual.append((year - 1, 12, "International", name, leaf_region, int(prev[1])))

    # Months where a region was only reported as a total (its countries show N/A): the remainder
    # goes to "Others <region>" so the countries still add up to the region total.
    for g, gm in group_rows.items():
        if not any(children[g]):
            continue
        label = SUBTOTALS[g]
        other = "Others Asia" if label == "Other Asia" else f"Others {label}"
        resid = [a - b for a, b in zip(gm, children[g])]
        if any(r > 0.5 for r in resid):
            for i, r in enumerate(resid, start=1):
                if r > 0.5:
                    rows.append((year, i, "International", other, label, int(round(r))))
            notes.append(f"{label}: {int(sum(r for r in resid if r > 0)):,} visitors reported only as a regional "
                         f"total were added to '{other}'")
    if na_rows:
        notes.append(f"N/A months (not yet reported separately) treated as 0 for: {', '.join(na_rows)}")
    if not rows:
        raise STBParseError("No nationality rows found in the PDF text.")
    df = pd.DataFrame(rows, columns=["year", "month", "visitor_type", "country", "region", "arrivals"])
    df = df.groupby(["year", "month", "visitor_type", "country", "region"], as_index=False, sort=False)["arrivals"].sum()

    # ---- validation against the report's own totals ---------------------------
    intl = df[df["visitor_type"] == "International"].groupby("month")["arrivals"].sum()
    if "TOTAL INTERNATIONAL" in totals:
        diff = [abs(intl.get(i + 1, 0) - v) for i, v in enumerate(totals["TOTAL INTERNATIONAL"])]
        notes.append("check: countries sum to Total International " +
                     ("OK" if max(diff) <= 1 else f"MISMATCH (max diff {max(diff):,.0f})"))
    if "GRAND TOTAL" in totals and "TOTAL MALAYSIAN" in totals and "TOTAL INTERNATIONAL" in totals:
        diff = [abs(a + b - g) for a, b, g in zip(totals["TOTAL INTERNATIONAL"], totals["TOTAL MALAYSIAN"],
                                                  totals["GRAND TOTAL"])]
        notes.append("check: International + Malaysian = Grand Total " +
                     ("OK" if max(diff) <= 1 else f"MISMATCH (max diff {max(diff):,.0f})"))

    cols = ["year", "months_covered", "visitor_type", "country", "region", "arrivals"]
    ann = pd.DataFrame(annual, columns=cols).drop_duplicates(cols[:4], keep="last")
    if not ann.empty and "TOTAL INTERNATIONAL" in prev_totals:
        notes.append(f"previous year ({year - 1}) comparison columns loaded: Jan-{MONTHS[n_months - 1]} and Jan-Dec")
        for idx, label in ((0, f"Jan-{MONTHS[n_months - 1]}"), (1, "Jan-Dec")):
            mc = n_months if idx == 0 else 12
            s = ann[(ann["visitor_type"] == "International") & (ann["months_covered"] == mc)]["arrivals"].sum()
            ok = abs(s - prev_totals["TOTAL INTERNATIONAL"][idx]) <= 1
            notes.append(f"check: {year - 1} {label} countries sum to Total International " +
                         ("OK" if ok else f"MISMATCH ({s:,.0f} vs {prev_totals['TOTAL INTERNATIONAL'][idx]:,.0f})"))
    df.attrs["annual"] = ann
    return df, notes


def parse_pdf(content: bytes) -> tuple[pd.DataFrame, list[str]]:
    text = extract_text(content)
    if not text.strip():
        raise STBParseError("The PDF has no text layer (scanned image). Type the table into Excel instead.")
    return parse_text(text)
