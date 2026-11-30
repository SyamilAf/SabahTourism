"""
Update pipeline: collect -> save raw -> clean/validate -> load (upsert) -> log.

Used by the scheduler (automatic), manage.py (manual)
and file loading (data/official folder or upload).
"""
from __future__ import annotations

import logging
import traceback

import pandas as pd

import config
from src import collectors, database, gtrends, processing

log = logging.getLogger(__name__)


def _status(stats: dict) -> str:
    return "success" if stats.get("inserted") or stats.get("updated") else "no_change"


def _merge(a: dict, b: dict) -> dict:
    return {k: a.get(k, 0) + b.get(k, 0) for k in set(a) | set(b)}


def _clean_annual(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    df["country"] = df["country"].map(processing.standardise_country)
    df["arrivals"] = df["arrivals"].round().astype(int)
    return df.drop_duplicates(["year", "months_covered", "visitor_type", "country"], keep="last")


def _load_arrivals(raw: pd.DataFrame, source: str, log_id: int, default_year=None):
    clean, report = processing.clean_arrivals(raw, default_year=default_year)
    report.notes = list(raw.attrs.get("notes", [])) + report.notes
    stats = database.upsert_arrivals(clean, source, log_id)
    annual = _clean_annual(raw.attrs.get("annual"))
    if not annual.empty:
        stats = _merge(stats, database.upsert_table("annual_arrivals", annual, source, log_id))
    stats.update(read=report.rows_in + len(annual), rejected=report.rows_rejected)
    return stats, report


def _load_rtsa(tables: dict, notes: list, log_id: int) -> dict:
    source = "DOSM_RTSA"
    stats, read = {}, 0
    for table in ("annual_arrivals", "hotel_supply", "hotel_guests", "tourism_indicators"):
        df = tables.get(table, pd.DataFrame())
        if table == "annual_arrivals":
            df = _clean_annual(df)
        if not df.empty:
            stats = _merge(stats, database.upsert_table(table, df, source, log_id))
            read += len(df)
    dom = tables.get("domestic_tourism")
    if dom is not None and not dom.empty:
        stats = _merge(stats, database.upsert_domestic(dom, source, log_id))
        read += len(dom)
    stats.update(read=read, rejected=0)
    return stats


def run_source(source_code: str, trigger: str = "manual") -> dict:
    """Run one automatic source. Never raises: failures are written to update_logs."""
    database.init_db()
    log_id = database.start_log(trigger, source_code)
    raw_file = None
    try:
        if source_code == "STB_WEB":
            raw, raw_file = collectors.fetch_stb_web()
            stats, report = _load_arrivals(raw, source_code, log_id)
            msg = report.summary()

        elif source_code == "DOSM_API":
            stats, msgs = {}, []
            for label, dataset_id in config.DOSM_DATASETS.items():
                raw, raw_file = collectors.fetch_dosm_api(dataset_id)
                clean, report = processing.clean_domestic(raw)
                s = database.upsert_domestic(clean, source_code, log_id)
                s.update(read=report.rows_in, rejected=report.rows_rejected)
                stats = _merge(stats, s)
                msgs.append(f"{label}: {report.summary()}")
            msg = " | ".join(msgs)

        else:
            raise ValueError(f"Source {source_code} cannot be run automatically.")

        status = _status(stats)
        database.finish_log(log_id, status, stats, msg, str(raw_file) if raw_file else None)
        return {"source": source_code, "status": status, "stats": stats, "message": msg}

    except Exception as exc:  # noqa: BLE001 - every failure must be logged, not crash the scheduler
        if isinstance(exc, collectors.CollectionError):
            log.warning("Update failed for %s: %s", source_code, exc)
        else:
            log.exception("Update failed for %s", source_code)
        msg = f"{type(exc).__name__}: {exc}"
        if not isinstance(exc, collectors.CollectionError):
            msg += "\n" + traceback.format_exc(limit=3)
        database.finish_log(log_id, "failed", {}, msg, str(raw_file) if raw_file else None)
        return {"source": source_code, "status": "failed", "stats": {}, "message": msg}


def run_all(trigger: str = "scheduled") -> list[dict]:
    """Run every automatic source (STB web page + DOSM API)."""
    return [run_source(code, trigger) for code in ("STB_WEB", "DOSM_API")]


def ingest_upload(content: bytes, filename: str, dataset: str = "arrivals",
                  default_year: int | None = None) -> dict:
    """
    Load a file (from data/official or given to manage.py load):
      * PDF  -> STB 'Visitor Arrivals By Nationality' or DOSM RTSA Sabah (detected automatically)
      * CSV / XLSX -> arrivals (long / wide / summary layouts) or DOSM domestic tourism
    """
    database.init_db()
    source = "MANUAL_UPLOAD"
    log_id = database.start_log("upload", source)
    raw_file = None
    try:
        if filename.lower().endswith(".pdf"):
            kind = collectors.pdf_kind(content)
            if kind == "rtsa":
                source = "DOSM_RTSA"
                tables, notes, raw_file = collectors.read_rtsa_pdf(content, filename)
                stats = _load_rtsa(tables, notes, log_id)
                status = _status(stats)
                msg = f"{filename}: " + "; ".join(notes)
                database.finish_log(log_id, status, stats, msg, str(raw_file), source_code=source)
                return {"source": source, "status": status, "stats": stats, "message": msg, "rejected": []}
            source = "STB_WEB"
            raw, raw_file = collectors._parse_pdf_bytes(content, source, filename)
            stats, report = _load_arrivals(raw, source, log_id)
        elif filename.lower().endswith(".csv") and gtrends.kind_of(content):
            source = "GOOGLE_TRENDS"
            raw_file = collectors._save_raw(content, source, filename)
            table, rows, notes = gtrends.parse(content, filename)
            stats = database.upsert_table(table, rows, source, log_id)
            stats.update(read=len(rows), rejected=0)
            status = _status(stats)
            msg = f"{filename}: " + "; ".join(notes)
            database.finish_log(log_id, status, stats, msg, str(raw_file), source_code=source)
            return {"source": source, "status": status, "stats": stats, "message": msg, "rejected": []}
        elif dataset == "arrivals":
            raw, raw_file = collectors.read_uploaded_file(content, filename)
            stats, report = _load_arrivals(raw, source, log_id, default_year)
        else:
            raw, raw_file = collectors.read_uploaded_file(content, filename)
            clean, report = processing.clean_domestic(raw)
            stats = database.upsert_domestic(clean, source, log_id)
            stats.update(read=report.rows_in, rejected=report.rows_rejected)
        status = _status(stats)
        msg = f"{filename}: {report.summary()}"
        database.finish_log(log_id, status, stats, msg, str(raw_file), source_code=source)
        return {"source": source, "status": status, "stats": stats, "message": msg,
                "rejected": report.rejected[:50]}
    except Exception as exc:  # noqa: BLE001
        msg = f"{filename}: {type(exc).__name__}: {exc}"
        database.finish_log(log_id, "failed", {}, msg, str(raw_file) if raw_file else None, source_code=source)
        return {"source": source, "status": "failed", "stats": {}, "message": msg, "rejected": []}


def official_files() -> list:
    exts = {".pdf", ".csv", ".xlsx", ".xls"}
    return sorted(p for p in config.OFFICIAL_DIR.iterdir() if p.suffix.lower() in exts)


def ingest_folder() -> list[dict]:
    """Load every file in data/official/ (oldest year first, so later reports win)."""
    return [ingest_upload(p.read_bytes(), p.name) for p in official_files()]


def ensure_seeded() -> None:
    """On first start (empty database): load every official file in data/official/."""
    database.init_db()
    n = database.query("SELECT (SELECT COUNT(*) FROM tourism_arrivals) * (SELECT COUNT(*) FROM hotel_guests) "
                       "* (SELECT COUNT(*) FROM search_interest) AS n")["n"].iloc[0]
    if n:
        return
    if official_files():
        ingest_folder()
