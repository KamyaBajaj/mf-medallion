"""Daily NAVAll pipeline: download -> parse -> Bronze -> Silver -> Gold.

A thin wrapper around the existing building blocks:
    parse_navall.py (CLI)  ->  load_navall.py  ->  refresh("silver"/"gold")

    python run_daily.py              # normal nightly run
    python run_daily.py --dry-run    # download + parse only, no Snowflake
    python run_daily.py --refresh    # refresh Silver/Gold even if Bronze already had the file
    python run_daily.py --no-refresh # load Bronze only

Safe to re-run: Bronze loading is skipped when the file is already there.
Exit code is non-zero on failure so cron / GitHub Actions can alert you.
"""
import argparse
import csv
import logging
import subprocess
import sys
from datetime import date
from pathlib import Path

from src.extract.fetch_navall import fetch_navall
from src.load.load_navall import load_navall
from src.load.sf_conn import get_connection

# ---- Integration point: adjust to wherever your refresh() function lives ----------
from src.pipeline.run_pipeline import refresh          # refresh("silver") / refresh("gold")
# -----------------------------------------------------------------------------------

log = logging.getLogger("run_daily")


def parse_to_csv(raw_path: Path, file_date: str) -> Path:
    """Reuse the parser's own command-line mode so there is one source of truth."""
    subprocess.run(
        [sys.executable, "-m", "src.extract.parse_navall",
         "--input", str(raw_path), "--file-date", file_date],
        check=True,
    )
    return Path("data/processed") / f"navall_{file_date}.csv"


def csv_rows(path: Path) -> int:
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1          # minus header


def bronze_rows(file_name: str) -> int:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM MF_DB.BRONZE.NAVALL_RAW WHERE FILE_NAME = %s", (file_name,))
        return cur.fetchone()[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-refresh", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s")

    try:
        log.info("1. Downloading NAVAll.txt ...")
        fetched = fetch_navall()
        file_date = str(fetched.nav_as_of or date.today())

        log.info("2. Parsing to CSV (NAV date %s) ...", file_date)
        csv_path = parse_to_csv(fetched.path, file_date)
        expected = csv_rows(csv_path)
        if args.dry_run:
            log.info("Dry run complete: %s rows ready in %s", f"{expected:,}", csv_path)
            return 0

        already = bronze_rows(fetched.path.name) == expected
        if already:
            log.info("3. BRONZE already has this file (%s rows); skipping load.", f"{expected:,}")
        else:
            log.info("3. Loading BRONZE ...")
            load_navall(str(csv_path))
            loaded = bronze_rows(fetched.path.name)
            if loaded != expected:
                raise RuntimeError(f"Bronze has {loaded} rows for this file, expected {expected}")

        if args.no_refresh or (already and not args.refresh):
            log.info("Nothing new to refresh.")
        else:
            log.info("4. Refreshing SILVER ...")
            refresh("silver")
            log.info("5. Refreshing GOLD ...")
            refresh("gold")
        log.info("PIPELINE COMPLETE")
        return 0
    except Exception:                                      # noqa: BLE001 - log and alert on anything
        log.exception("PIPELINE FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
