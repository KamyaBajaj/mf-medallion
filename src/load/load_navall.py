import argparse
import uuid
import csv
from pathlib import Path

from src.load.sf_conn import get_connection

STAGE = "@MF_DB.BRONZE.RAW_STAGE/navall/"


def log_step(cur, run_id, step, status, rows_in=None, rows_out=None, message=None):
    cur.execute(
        """INSERT INTO MF_DB.OPS.PIPELINE_RUN_LOG
           (RUN_ID, STEP_NAME, STATUS, ROWS_IN, ROWS_OUT, MESSAGE, ENDED_AT)
           VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP())""",
        (run_id, step, status, rows_in, rows_out, message),
    )


def load_navall(csv_path):
    csv_path = Path(csv_path).resolve()
    staged_name = csv_path.name + ".gz"          # PUT auto-compresses to .gz
    run_id = uuid.uuid4().hex[:12]

        # read the source file name/date stamped into the CSV, and count its rows
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        first = next(reader, None)
        if first is None:
            raise ValueError(f"{csv_path.name} has no data rows")
        src_file, src_date = first["file_name"], first["file_date"]
        source_rows = 1 + sum(1 for _ in reader)

    with get_connection() as conn:
        cur = conn.cursor()
        try:
            log_step(cur, run_id, "load_navall_bronze", "STARTED", rows_in=source_rows)

            # 1. upload to the internal stage (skips if the same file is already there)
            cur.execute(
                f"PUT file://{csv_path.as_posix()} {STAGE} AUTO_COMPRESS=TRUE OVERWRITE=FALSE"
            )
            print("PUT:", cur.fetchall())

            # 2. bulk load; COPY remembers loaded files, so a rerun loads 0 files
            cur.execute(
                f"""
                COPY INTO MF_DB.BRONZE.NAVALL_RAW
                  (SCHEME_CODE, ISIN_PAYOUT_GROWTH, ISIN_REINVESTMENT, SCHEME_NAME, PLAN,
                   OPTION, NAV, NAV_DATE, AMC_NAME, CATEGORY_HEADER, FILE_NAME, FILE_DATE, RUN_ID)
                FROM (
                  SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, TO_DATE($12), '{run_id}'
                  FROM {STAGE}
                )
                FILES = ('{staged_name}')
                FILE_FORMAT = (FORMAT_NAME = 'MF_DB.BRONZE.CSV_FMT')
                ON_ERROR = 'ABORT_STATEMENT'
                """
            )
            print("COPY:", cur.fetchall())

            # 3. verify: rows in Snowflake for this file vs rows in the CSV
            cur.execute(
                "SELECT COUNT(*) FROM MF_DB.BRONZE.NAVALL_RAW "
                "WHERE FILE_NAME = %s AND FILE_DATE = %s",
                (src_file, src_date),
            )
            loaded = cur.fetchone()[0]
            status = "SUCCESS" if loaded == source_rows else "FAILED"
            log_step(cur, run_id, "load_navall_bronze", status,
                     rows_in=source_rows, rows_out=loaded,
                     message=f"file={csv_path.name}")
            print(f"{status}: CSV rows={source_rows}, rows in Bronze for this file={loaded}")
        except Exception as e:
            log_step(cur, run_id, "load_navall_bronze", "FAILED", message=str(e)[:500])
            raise


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    load_navall(ap.parse_args().csv)