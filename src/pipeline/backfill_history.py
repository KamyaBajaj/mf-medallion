"""One-time, resumable NAV history backfill from mfapi.in.

Test:  python -m src.pipeline.backfill_history --limit 20
Full:  python -m src.pipeline.backfill_history
"""
import argparse
import csv
import logging
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests

from src.load.sf_conn import get_connection

API_URL = "https://api.mfapi.in/mf"
TABLE = "MF_DB.BRONZE.NAV_HISTORY_MFAPI"
STAGE = "@MF_DB.BRONZE.RAW_STAGE/history_api"
BATCH_SCHEMES = 100

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("backfill")
logging.getLogger("snowflake").setLevel(logging.WARNING)


def pending_schemes() -> list[int]:
    """Create the table if needed and return schemes that are not loaded yet."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE} (
                SCHEME_CODE NUMBER, NAV_DATE DATE, NAV NUMBER(18,6), RUN_ID STRING,
                LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP())
        """)
        cur.execute(f"""
            SELECT DISTINCT SCHEME_CODE FROM MF_DB.GOLD_DBT.DIM_SCHEME
            WHERE SCHEME_CODE NOT IN (SELECT DISTINCT SCHEME_CODE FROM {TABLE})
            ORDER BY 1
        """)
        return [int(row[0]) for row in cur.fetchall()]


def fetch(session: requests.Session, code: int) -> list[tuple] | None:
    """Return the full history of one scheme, or None if every attempt failed."""
    for attempt in range(1, 5):
        try:
            response = session.get(f"{API_URL}/{code}", timeout=60)
            if response.status_code == 429:          # rate limited: wait longer
                time.sleep(30 * attempt)
                continue
            response.raise_for_status()
            rows = []
            for item in response.json().get("data", []):
                try:
                    day = datetime.strptime(item["date"], "%d-%m-%Y").date()
                    nav = float(item["nav"])
                except (KeyError, ValueError, TypeError):
                    continue
                if nav > 0:
                    rows.append((code, day.isoformat(), nav))
            return rows
        except (requests.RequestException, ValueError) as error:
            logger.warning("Scheme %s attempt %s failed: %s", code, attempt, error)
            time.sleep(2 * attempt)
    return None


def flush(rows: list[tuple], run_id: str) -> None:
    """Write a batch to a file and COPY it in, using a fresh connection."""
    if not rows:
        return
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"history_{run_id}_{uuid.uuid4().hex[:8]}.csv"
        with path.open("w", newline="") as file:
            csv.writer(file).writerows((*row, run_id) for row in rows)
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(f"PUT file://{path.as_posix()} {STAGE}/ AUTO_COMPRESS=TRUE")
            cur.execute(f"""
                COPY INTO {TABLE} (SCHEME_CODE, NAV_DATE, NAV, RUN_ID)
                FROM {STAGE}/
                FILES = ('{path.name}.gz')
                FILE_FORMAT = (TYPE = CSV)
                ON_ERROR = 'ABORT_STATEMENT'
                PURGE = TRUE
            """)
    logger.info("Loaded %s rows", len(rows))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="only load this many schemes")
    args = parser.parse_args()

    codes = pending_schemes()
    if args.limit:
        codes = codes[: args.limit]
    logger.info("Schemes to fetch: %s", len(codes))

    run_id = uuid.uuid4().hex[:12]
    session = requests.Session()
    rows, failed, empty = [], [], 0
    for number, code in enumerate(codes, start=1):
        result = fetch(session, code)
        if result is None:
            failed.append(code)
        elif not result:
            empty += 1
        else:
            rows.extend(result)
        if number % BATCH_SCHEMES == 0:
            flush(rows, run_id)
            rows = []
            logger.info("Progress: %s of %s", number, len(codes))
        time.sleep(0.5)                              # be gentle with a free API
    flush(rows, run_id)
    logger.info("Done. Failed: %s, no data: %s", len(failed), empty)
    if failed:
        logger.info("Run again to retry: %s", failed[:20])


if __name__ == "__main__":
    main()
