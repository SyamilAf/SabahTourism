"""
Data collection (extraction) layer.

Each collector returns (raw_dataframe, raw_file_path). The original response /
file is always saved under data/raw/ with a timestamp so it can be audited
later, before any cleaning happens.
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from urllib.parse import urljoin
from pathlib import Path

import pandas as pd
import requests

import config
from src import rtsa_pdf, stb_pdf


class CollectionError(Exception):
    """Raised when a source cannot be reached or does not contain usable data."""


def _raw_path(source_code: str, suffix: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return config.RAW_DIR / f"{source_code}_{stamp}{suffix}"


def _get(url: str, **params) -> requests.Response:
    try:
        resp = requests.get(url, params=params or None, headers=config.HTTP_HEADERS, timeout=config.HTTP_TIMEOUT)
        resp.raise_for_status()
        return resp
    except requests.RequestException as exc:
        raise CollectionError(f"Could not reach {url}: {exc}") from exc


# ---------------------------------------------------------------------------
# 1. Sabah Tourism Board (statistics page -> PDF reports, or HTML tables)
# ---------------------------------------------------------------------------
PDF_LINK = re.compile(r'href=["\']([^"\']*visitor[^"\']*\.pdf)["\']', re.I)


def _save_raw(content: bytes, source_code: str, name: str) -> Path:
    raw_file = _raw_path(source_code, "_" + re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name))
    raw_file.write_bytes(content)
    return raw_file


def _parse_pdf_bytes(content: bytes, source_code: str, name: str) -> tuple[pd.DataFrame, Path]:
    """STB 'Visitor Arrivals By Nationality' PDF -> monthly long table (+ attrs: notes, annual)."""
    raw_file = _save_raw(content, source_code, name)
    try:
        df, notes = stb_pdf.parse_pdf(content)
    except stb_pdf.STBParseError as exc:
        raise CollectionError(f"{name}: {exc}") from exc
    df.attrs["notes"] = notes
    return df, raw_file


def pdf_kind(content: bytes) -> str:
    """'rtsa' for the DOSM Regional Tourism Satellite Account, 'stb' for STB arrival reports."""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        head = "\n".join((p.extract_text() or "") for p in pdf.pages[:6])
    if rtsa_pdf.is_rtsa_text(head):
        return "rtsa"
    if stb_pdf.is_stb_pdf_text(head):
        return "stb"
    raise CollectionError("PDF not recognised: expected an STB 'Visitor Arrivals By Nationality' report "
                          "or a DOSM 'Regional Tourism Satellite Account Sabah' report.")


def read_rtsa_pdf(content: bytes, name: str) -> tuple[dict, list[str], Path]:
    raw_file = _save_raw(content, "DOSM_RTSA", name)
    try:
        tables, notes = rtsa_pdf.parse_pdf(content)
    except rtsa_pdf.RTSAParseError as exc:
        raise CollectionError(f"{name}: {exc}") from exc
    return tables, notes, raw_file


def fetch_stb_web(url: str | None = None) -> tuple[pd.DataFrame, Path]:
    """
    1. Download every PDF listed in config.STB_PDF_URLS (direct links), and
    2. open the STB statistics page and download each linked 'visitor...pdf' report.
    Each PDF is parsed with src.stb_pdf. If the page has no PDF links, any HTML
    table that looks like arrival statistics is used instead.
    """
    url = url or config.DATA_SOURCES["STB_WEB"]["url"]
    frames, notes, raw_file, errors = [], [], None, []
    pdf_urls = list(config.STB_PDF_URLS)
    page = None
    try:
        page = _get(url)
        raw_file = _raw_path("STB_WEB", ".html")
        raw_file.write_bytes(page.content)
        pdf_urls += [urljoin(url, h) for h in PDF_LINK.findall(page.text)]
    except CollectionError as exc:
        if not pdf_urls:
            raise
        errors.append(str(exc))

    annual = []
    for pdf_url in dict.fromkeys(pdf_urls):            # de-duplicate, keep order
        try:
            df, raw_file = _parse_pdf_bytes(_get(pdf_url).content, "STB_WEB", pdf_url)
            frames.append(df)
            annual.append(df.attrs.get("annual", pd.DataFrame()))
            notes += [f"{Path(pdf_url).name}: " + "; ".join(df.attrs["notes"])]
        except CollectionError as exc:
            errors.append(str(exc))
    if frames:
        out = pd.concat(frames, ignore_index=True)
        out.attrs["notes"] = notes + [f"skipped: {e}" for e in errors]
        out.attrs["annual"] = pd.concat(annual, ignore_index=True)
        return out, raw_file
    if page is None:
        raise CollectionError("; ".join(errors))

    try:
        tables = pd.read_html(io.StringIO(page.text))
    except ValueError as exc:
        raise CollectionError("No HTML tables found on the STB page (data may be published as PDF).") from exc

    wanted = []
    for t in tables:
        cols = " ".join(str(c).lower() for c in t.columns)
        if any(k in cols for k in ("nationality", "country", "market", "domestic", "jan")):
            wanted.append(t)
    if not wanted:
        raise CollectionError("HTML tables found, but none look like visitor-arrival statistics.")
    return pd.concat(wanted, ignore_index=True), raw_file


# ---------------------------------------------------------------------------
# 2. OpenDOSM / data.gov.my API (JSON)
# ---------------------------------------------------------------------------
def fetch_dosm_api(dataset_id: str, limit: int | None = None) -> tuple[pd.DataFrame, Path]:
    """
    Query the data.gov.my data catalogue API, e.g.
        https://api.data.gov.my/data-catalogue?id=<dataset_id>
    Rows with a `state` column are filtered to Sabah on the server side.
    """
    base = config.DATA_SOURCES["DOSM_API"]["url"]
    params = {"id": dataset_id}
    if limit:
        params["limit"] = limit
    params["ifilter"] = "sabah@state"
    resp = _get(base, **params)
    raw_file = _raw_path(f"DOSM_{dataset_id}", ".json")
    raw_file.write_bytes(resp.content)

    try:
        payload = resp.json()
    except json.JSONDecodeError as exc:
        raise CollectionError("DOSM API did not return JSON.") from exc
    if isinstance(payload, dict) and "error" in payload:
        raise CollectionError(f"DOSM API error: {payload['error']}")
    records = payload if isinstance(payload, list) else payload.get("data", [])
    if not records:
        raise CollectionError(f"DOSM dataset '{dataset_id}' returned no rows for Sabah.")
    return pd.DataFrame(records), raw_file


# ---------------------------------------------------------------------------
# 3. Manual upload (CSV / XLSX)
# ---------------------------------------------------------------------------
def read_uploaded_file(content: bytes, filename: str) -> tuple[pd.DataFrame, Path]:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".csv", ".xlsx", ".xls"):
        raise CollectionError("Only PDF (STB report), CSV, XLSX or XLS files are supported.")
    raw_file = _raw_path("MANUAL_UPLOAD", suffix)
    raw_file.write_bytes(content)
    try:
        if suffix == ".csv":
            df = pd.read_csv(io.BytesIO(content))
        else:
            sheets = pd.read_excel(io.BytesIO(content), sheet_name=None)
            df = pd.concat(sheets.values(), ignore_index=True)
    except Exception as exc:  # noqa: BLE001 - report any parser error
        raise CollectionError(f"Could not read {filename}: {exc}") from exc
    if df.empty:
        raise CollectionError(f"{filename} contains no rows.")
    return df, raw_file
