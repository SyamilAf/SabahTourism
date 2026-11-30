"""
Database layer (SQLite).

Tables
------
tourism_arrivals   monthly visitor arrivals to Sabah by visitor type and nationality
domestic_tourism   annual domestic tourism statistics for Sabah (DOSM)
data_sources       registry of every data source the system knows about
update_logs        one row per automatic / manual update run
annual_arrivals    annual (or year-to-date) arrivals by nationality, from reports that
                   only publish yearly totals (RTSA tables, STB previous-year columns)
hotel_supply       number of hotels and rooms by star rating / location (NAPIC)
hotel_guests       hotel guests (occupants), domestic vs international, Sabah & Malaysia (MOTAC)
search_interest    Google Trends interest over time (one snapshot per export)
search_regions     Google Trends interest by state
search_queries     Google Trends top / rising related searches
tourism_indicators other annual indicators (length of stay, nights, accommodation spending,
                   homestays, ...) stored as indicator / value / unit
data_sources       registry of every data source the system knows about
update_logs        one row per automatic / manual update run
data_revisions     previous values kept whenever a source revises a published figure
                   (history is preserved instead of overwritten)
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS data_sources (
    source_code   TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    organisation  TEXT,
    url           TEXT,
    method        TEXT CHECK (method IN ('api','web','file','sample')),
    frequency     TEXT,
    description   TEXT,
    last_success  TEXT
);

CREATE TABLE IF NOT EXISTS tourism_arrivals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    period        TEXT    NOT NULL,              -- first day of month, YYYY-MM-01
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    visitor_type  TEXT    NOT NULL CHECK (visitor_type IN ('Domestic','International')),
    country       TEXT    NOT NULL,              -- 'Malaysia' for domestic visitors
    region        TEXT,
    arrivals      INTEGER NOT NULL CHECK (arrivals >= 0),
    source_code   TEXT    NOT NULL REFERENCES data_sources(source_code),
    loaded_at     TEXT    NOT NULL,
    UNIQUE (period, visitor_type, country)       -- prevents duplicate records
);
CREATE INDEX IF NOT EXISTS idx_arrivals_period ON tourism_arrivals(period);

CREATE TABLE IF NOT EXISTS domestic_tourism (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    year               INTEGER NOT NULL,
    state              TEXT    NOT NULL,
    domestic_visitors  INTEGER,
    domestic_trips     INTEGER,
    expenditure_rm_mil REAL,
    source_code        TEXT NOT NULL REFERENCES data_sources(source_code),
    loaded_at          TEXT NOT NULL,
    UNIQUE (year, state)
);

CREATE TABLE IF NOT EXISTS annual_arrivals (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    months_covered INTEGER NOT NULL CHECK (months_covered BETWEEN 1 AND 12),  -- 12 = full year, 8 = Jan-Aug
    visitor_type   TEXT    NOT NULL CHECK (visitor_type IN ('Domestic','International')),
    country        TEXT    NOT NULL,
    region         TEXT,
    arrivals       INTEGER NOT NULL CHECK (arrivals >= 0),
    source_code    TEXT    NOT NULL REFERENCES data_sources(source_code),
    loaded_at      TEXT    NOT NULL,
    UNIQUE (year, months_covered, visitor_type, country)
);

CREATE TABLE IF NOT EXISTS hotel_supply (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    dimension      TEXT    NOT NULL CHECK (dimension IN ('star_rating','location')),
    category       TEXT    NOT NULL,
    hotels         INTEGER,
    rooms          INTEGER,
    source_code    TEXT    NOT NULL REFERENCES data_sources(source_code),
    loaded_at      TEXT    NOT NULL,
    UNIQUE (year, dimension, category)
);

CREATE TABLE IF NOT EXISTS hotel_guests (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    area           TEXT    NOT NULL CHECK (area IN ('Sabah','Malaysia')),
    guest_type     TEXT    NOT NULL CHECK (guest_type IN ('Domestic','International')),
    guests         INTEGER NOT NULL CHECK (guests >= 0),
    source_code    TEXT    NOT NULL REFERENCES data_sources(source_code),
    loaded_at      TEXT    NOT NULL,
    UNIQUE (year, area, guest_type)
);

CREATE TABLE IF NOT EXISTS tourism_indicators (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    indicator      TEXT    NOT NULL,
    value          REAL,
    unit           TEXT,
    source_code    TEXT    NOT NULL REFERENCES data_sources(source_code),
    loaded_at      TEXT    NOT NULL,
    UNIQUE (year, indicator)
);

CREATE TABLE IF NOT EXISTS search_interest (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_date  TEXT NOT NULL,            -- export window (each export is a separate snapshot,
    end_date    TEXT NOT NULL,            --  because Google rescales 0-100 per window)
    geo         TEXT NOT NULL,
    keyword     TEXT NOT NULL,
    period      TEXT NOT NULL,
    interest    REAL CHECK (interest BETWEEN 0 AND 100),
    partial     INTEGER DEFAULT 0,        -- 1 = period not complete when exported
    source_code TEXT NOT NULL REFERENCES data_sources(source_code),
    loaded_at   TEXT NOT NULL,
    UNIQUE (start_date, end_date, geo, keyword, period)
);

CREATE TABLE IF NOT EXISTS search_regions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL,
    geo         TEXT NOT NULL,
    keyword     TEXT NOT NULL,
    region      TEXT NOT NULL,
    interest    REAL,
    source_code TEXT NOT NULL REFERENCES data_sources(source_code),
    loaded_at   TEXT NOT NULL,
    UNIQUE (start_date, end_date, geo, keyword, region)
);

CREATE TABLE IF NOT EXISTS search_queries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL,
    geo         TEXT NOT NULL,
    keyword     TEXT NOT NULL,
    list_type   TEXT NOT NULL CHECK (list_type IN ('top','rising')),
    query       TEXT NOT NULL,
    rank        INTEGER,
    interest    REAL,
    change_pct  REAL,                     -- NULL when Google reports "Breakout"
    breakout    INTEGER DEFAULT 0,        -- 1 = growth above 5000%
    source_code TEXT NOT NULL REFERENCES data_sources(source_code),
    loaded_at   TEXT NOT NULL,
    UNIQUE (start_date, end_date, geo, keyword, list_type, query)
);

CREATE TABLE IF NOT EXISTS update_logs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at     TEXT NOT NULL,
    finished_at    TEXT,
    trigger_type   TEXT CHECK (trigger_type IN ('scheduled','manual','upload','seed')),
    source_code    TEXT,
    status         TEXT CHECK (status IN ('running','success','no_change','failed')),
    rows_read      INTEGER DEFAULT 0,
    rows_inserted  INTEGER DEFAULT 0,
    rows_updated   INTEGER DEFAULT 0,
    rows_skipped   INTEGER DEFAULT 0,
    rows_rejected  INTEGER DEFAULT 0,
    raw_file       TEXT,
    message        TEXT
);

CREATE TABLE IF NOT EXISTS data_revisions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name    TEXT NOT NULL,
    record_key    TEXT NOT NULL,
    old_value     REAL,
    new_value     REAL,
    old_source    TEXT,
    new_source    TEXT,
    revised_at    TEXT NOT NULL,
    log_id        INTEGER REFERENCES update_logs(id)
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def get_conn(db_path=None):
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path=None) -> None:
    """Create tables (idempotent) and register the configured data sources."""
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA)
        for code, s in config.DATA_SOURCES.items():
            conn.execute(
                """INSERT INTO data_sources (source_code,name,organisation,url,method,frequency,description)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(source_code) DO UPDATE SET
                     name=excluded.name, organisation=excluded.organisation, url=excluded.url,
                     method=excluded.method, frequency=excluded.frequency,
                     description=excluded.description""",
                (code, s["name"], s["organisation"], s["url"], s["method"], s["frequency"], s["description"]),
            )


# ---------------------------------------------------------------------------
# Update logs
# ---------------------------------------------------------------------------
def start_log(trigger_type: str, source_code: str, db_path=None) -> int:
    with get_conn(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO update_logs (started_at,trigger_type,source_code,status) VALUES (?,?,?, 'running')",
            (now(), trigger_type, source_code),
        )
        return cur.lastrowid


def finish_log(log_id: int, status: str, stats: dict | None = None, message: str = "",
               raw_file: str | None = None, db_path=None, source_code: str | None = None) -> None:
    stats = stats or {}
    with get_conn(db_path) as conn:
        if source_code:
            conn.execute("UPDATE update_logs SET source_code=? WHERE id=?", (source_code, log_id))
        conn.execute(
            """UPDATE update_logs SET finished_at=?, status=?, rows_read=?, rows_inserted=?,
                      rows_updated=?, rows_skipped=?, rows_rejected=?, raw_file=?, message=?
               WHERE id=?""",
            (now(), status, stats.get("read", 0), stats.get("inserted", 0), stats.get("updated", 0),
             stats.get("skipped", 0), stats.get("rejected", 0), raw_file, message[:2000], log_id),
        )
        if status in ("success", "no_change"):
            row = conn.execute("SELECT source_code FROM update_logs WHERE id=?", (log_id,)).fetchone()
            if row:
                conn.execute("UPDATE data_sources SET last_success=? WHERE source_code=?", (now(), row[0]))


# ---------------------------------------------------------------------------
# Upserts that keep history
# ---------------------------------------------------------------------------
def upsert_arrivals(df: pd.DataFrame, source_code: str, log_id: int | None = None, db_path=None) -> dict:
    """
    Insert clean arrival rows.
      * new key                     -> inserted
      * same key, same value        -> skipped (duplicate)
      * same key, different value   -> old value archived in data_revisions, row updated
    """
    stats = {"inserted": 0, "updated": 0, "skipped": 0}
    ts = now()
    with get_conn(db_path) as conn:
        for r in df.itertuples(index=False):
            existing = conn.execute(
                "SELECT id, arrivals, source_code FROM tourism_arrivals WHERE period=? AND visitor_type=? AND country=?",
                (r.period, r.visitor_type, r.country),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """INSERT INTO tourism_arrivals
                       (period,year,month,visitor_type,country,region,arrivals,source_code,loaded_at)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (r.period, int(r.year), int(r.month), r.visitor_type, r.country, r.region,
                     int(r.arrivals), source_code, ts),
                )
                stats["inserted"] += 1
            elif int(existing[1]) == int(r.arrivals):
                stats["skipped"] += 1
            else:
                conn.execute(
                    """INSERT INTO data_revisions
                       (table_name,record_key,old_value,new_value,old_source,new_source,revised_at,log_id)
                       VALUES ('tourism_arrivals',?,?,?,?,?,?,?)""",
                    (f"{r.period}|{r.visitor_type}|{r.country}", existing[1], int(r.arrivals),
                     existing[2], source_code, ts, log_id),
                )
                conn.execute(
                    "UPDATE tourism_arrivals SET arrivals=?, region=?, source_code=?, loaded_at=? WHERE id=?",
                    (int(r.arrivals), r.region, source_code, ts, existing[0]),
                )
                stats["updated"] += 1
    return stats


def upsert_domestic(df: pd.DataFrame, source_code: str, log_id: int | None = None, db_path=None) -> dict:
    stats = {"inserted": 0, "updated": 0, "skipped": 0}
    ts = now()
    cols = ["domestic_visitors", "domestic_trips", "expenditure_rm_mil"]
    with get_conn(db_path) as conn:
        for r in df.itertuples(index=False):
            existing = conn.execute(
                f"SELECT id, {', '.join(cols)}, source_code FROM domestic_tourism WHERE year=? AND state=?",
                (int(r.year), r.state),
            ).fetchone()
            new_vals = tuple(
                None if pd.isna(getattr(r, c)) else (float(getattr(r, c)) if c == "expenditure_rm_mil"
                                                     else int(getattr(r, c)))
                for c in cols)
            if existing is None:
                conn.execute(
                    """INSERT INTO domestic_tourism
                       (year,state,domestic_visitors,domestic_trips,expenditure_rm_mil,source_code,loaded_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (int(r.year), r.state, *new_vals, source_code, ts),
                )
                stats["inserted"] += 1
            elif tuple(existing[1:4]) == new_vals:
                stats["skipped"] += 1
            else:
                for c, old, new in zip(cols, existing[1:4], new_vals):
                    if old != new:
                        conn.execute(
                            """INSERT INTO data_revisions
                               (table_name,record_key,old_value,new_value,old_source,new_source,revised_at,log_id)
                               VALUES ('domestic_tourism',?,?,?,?,?,?,?)""",
                            (f"{r.year}|{r.state}|{c}", old, new, existing[4], source_code, ts, log_id),
                        )
                conn.execute(
                    f"UPDATE domestic_tourism SET {', '.join(c + '=?' for c in cols)}, source_code=?, loaded_at=? WHERE id=?",
                    (*new_vals, source_code, ts, existing[0]),
                )
                stats["updated"] += 1
    return stats


TABLE_KEYS = {
    "annual_arrivals": (["year", "months_covered", "visitor_type", "country"], ["arrivals", "region"]),
    "hotel_supply": (["year", "dimension", "category"], ["hotels", "rooms"]),
    "hotel_guests": (["year", "area", "guest_type"], ["guests"]),
    "tourism_indicators": (["year", "indicator"], ["value", "unit"]),
    "search_interest": (["start_date", "end_date", "geo", "keyword", "period"], ["interest", "partial"]),
    "search_regions": (["start_date", "end_date", "geo", "keyword", "region"], ["interest"]),
    "search_queries": (["start_date", "end_date", "geo", "keyword", "list_type", "query"],
                       ["rank", "interest", "change_pct", "breakout"]),
}


def _py(v):
    """numpy / pandas scalar -> plain Python value that sqlite3 can bind."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if hasattr(v, "item"):
        return v.item()
    return v


def upsert_table(table: str, df: pd.DataFrame, source_code: str, log_id: int | None = None,
                 db_path=None) -> dict:
    """
    Generic history-preserving upsert for the annual tables in TABLE_KEYS.
    New key -> insert; same values -> skip; changed numeric value -> archive old value, update.
    """
    keys, vals = TABLE_KEYS[table]
    stats = {"inserted": 0, "updated": 0, "skipped": 0}
    ts = now()
    with get_conn(db_path) as conn:
        for r in df.to_dict("records"):
            kv = [_py(r[k]) for k in keys]
            nv = [_py(r.get(v)) for v in vals]
            where = " AND ".join(f"{k}=?" for k in keys)
            old = conn.execute(f"SELECT id, {', '.join(vals)}, source_code FROM {table} WHERE {where}", kv).fetchone()
            if old is None:
                cols = keys + vals + ["source_code", "loaded_at"]
                conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                             kv + nv + [source_code, ts])
                stats["inserted"] += 1
                continue
            changed = [(v, o, n) for v, o, n in zip(vals, old[1:1 + len(vals)], nv) if o != n]
            if not changed:
                stats["skipped"] += 1
                continue
            for v, o, n in changed:
                if isinstance(n, (int, float)) or isinstance(o, (int, float)):
                    conn.execute(
                        """INSERT INTO data_revisions
                           (table_name,record_key,old_value,new_value,old_source,new_source,revised_at,log_id)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (table, "|".join(map(str, kv)) + f"|{v}", o, n, old[-1], source_code, ts, log_id))
            conn.execute(f"UPDATE {table} SET {', '.join(v + '=?' for v in vals)}, source_code=?, loaded_at=? "
                         f"WHERE id=?", nv + [source_code, ts, old[0]])
            stats["updated"] += 1
    return stats


# ---------------------------------------------------------------------------
# Read helpers
# ---------------------------------------------------------------------------
def query(sql: str, params=(), db_path=None) -> pd.DataFrame:
    with get_conn(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def load_arrivals(db_path=None) -> pd.DataFrame:
    df = query("SELECT * FROM tourism_arrivals ORDER BY period, visitor_type, country", db_path=db_path)
    if not df.empty:
        df["period"] = pd.to_datetime(df["period"])
    return df


def load_domestic(db_path=None) -> pd.DataFrame:
    return query("SELECT * FROM domestic_tourism WHERE state='Sabah' ORDER BY year", db_path=db_path)


def load_table(table: str, db_path=None) -> pd.DataFrame:
    return query(f"SELECT * FROM {table} ORDER BY year", db_path=db_path)


def load_latest_snapshot(table: str, db_path=None) -> pd.DataFrame:
    """Rows of the most recent Google Trends export (latest end date, then longest window)."""
    return query(f"""SELECT * FROM {table} WHERE (end_date, start_date) = (
                        SELECT end_date, start_date FROM {table} ORDER BY end_date DESC, start_date ASC LIMIT 1)
                     ORDER BY id""", db_path=db_path)


def load_logs(limit: int = 200, db_path=None) -> pd.DataFrame:
    return query("SELECT * FROM update_logs ORDER BY id DESC LIMIT ?", (limit,), db_path=db_path)


def load_sources(db_path=None) -> pd.DataFrame:
    return query("SELECT * FROM data_sources", db_path=db_path)


def load_revisions(limit: int = 500, db_path=None) -> pd.DataFrame:
    return query("SELECT * FROM data_revisions ORDER BY id DESC LIMIT ?", (limit,), db_path=db_path)


def delete_source_rows(source_code: str, db_path=None) -> int:
    """Remove all rows loaded from one source."""
    with get_conn(db_path) as conn:
        n = 0
        for t in ("tourism_arrivals", "domestic_tourism", *TABLE_KEYS):
            n += conn.execute(f"DELETE FROM {t} WHERE source_code=?", (source_code,)).rowcount
        return n
