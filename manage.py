"""
Backend command-line tool for the Sabah Tourism Analytics system.

  python manage.py status              database summary and last updates
  python manage.py load                load every file in data/official/ (PDF / CSV / XLSX)
  python manage.py load FILE [FILE..]  load specific files
  python manage.py update              collect from the official sources now (STB web, DOSM API)
  python manage.py logs [N]            show the last N update log entries (default 15)
  python manage.py reset               delete the database and rebuild it from data/official/
  python manage.py scheduler           run the monthly automatic update in the foreground
"""
import logging
import sys
from pathlib import Path

import pandas as pd

import config
from src import database, pipeline

pd.set_option("display.width", 160)
pd.set_option("display.max_colwidth", 70)


def _print(r: dict) -> None:
    s = r.get("stats", {})
    print(f"[{r['status'].upper():9}] {r['source']:13} inserted={s.get('inserted', 0)} updated={s.get('updated', 0)} "
          f"skipped={s.get('skipped', 0)} rejected={s.get('rejected', 0)}")
    for part in str(r["message"]).split("; "):
        print("      ", part)


def status() -> None:
    database.init_db()
    for t in ("tourism_arrivals", "annual_arrivals", "hotel_supply", "hotel_guests", "tourism_indicators",
              "search_interest", "search_regions", "search_queries", "domestic_tourism", "update_logs",
              "data_revisions"):
        q = database.query(f"SELECT COUNT(*) n FROM {t}")
        print(f"{t:20} {int(q['n'][0]):>7,} rows")
    print("\nSources:")
    print(database.load_sources()[["source_code", "last_success"]].to_string(index=False))


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else "help"
    if cmd == "status":
        status()
    elif cmd == "load":
        files = [Path(a) for a in argv[1:]] or pipeline.official_files()
        if not files:
            print(f"No files in {config.OFFICIAL_DIR}")
        for f in files:
            print(f"\n== {f.name}")
            _print(pipeline.ingest_upload(f.read_bytes(), f.name))
    elif cmd == "update":
        for r in pipeline.run_all(trigger="manual"):
            _print(r)
    elif cmd == "logs":
        n = int(argv[1]) if len(argv) > 1 else 15
        print(database.load_logs(n)[["id", "started_at", "trigger_type", "source_code", "status",
                                     "rows_inserted", "rows_updated", "rows_skipped", "message"]].to_string(index=False))
    elif cmd == "reset":
        if config.DB_PATH.exists():
            config.DB_PATH.unlink()
            print(f"Deleted {config.DB_PATH}")
        pipeline.ensure_seeded()
        status()
    elif cmd == "scheduler":
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        import runpy
        runpy.run_module("src.scheduler", run_name="__main__")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
