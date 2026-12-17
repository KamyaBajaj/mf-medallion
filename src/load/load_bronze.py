import argparse
import csv
import sys
import uuid
from pathlib import Path

from src.load.load_navall import log_step
from src.load.sf_conn import get_connection

csv.field_size_limit(sys.maxsize)          # scheme JSON rows can be 600 KB+

DAY_COLS = [f"D{i:02d}" for i in range(1, 32)]

DATASETS = {
    "scheme": {                             # CSV: id,isin,url,scheme_name,data,created_at,updated_at
        "subdir": "scheme",
        "table": "MC_SCHEME_RAW",
        "columns": ["ID", "ISIN", "URL", "SCHEME_NAME", "DATA", "CREATED_AT", "UPDATED_AT"],
        "exprs": ["$1", "$2", "$3", "$4", "PARSE_JSON($5)", "$6", "$7"],
    },
    "history": {                            # CSV: isin,nav_year,nav_month,d01..d31,created_at,updated_at
        "subdir": "nav_history",
        "table": "NAV_HISTORY_WIDE_RAW",
        "columns": ["ISIN", "NAV_YEAR", "NAV_MONTH"] + DAY_COLS + ["CREATED_AT", "UPDATED_AT"],
        "exprs": [f"${i}" for i in range(1, 37)],     # 3 + 31 + 2 = 36 fields
    },
    "amfi_scheme": {
        "subdir": "amfi_scheme",
        "table": "AMFI_SCHEME_RAW",
        "columns": ["AMC", "CODE", "SCHEME_NAME", "SCHEME_TYPE", "SCHEME_CATEGORY",
                    "SCHEME_NAV_NAME", "SCHEME_MIN_AMOUNT", "LAUNCH_DATE",
                    "CLOSURE_DATE", "ISIN_RAW"],
        "exprs": [f"${i}" for i in range(1, 11)],
    },
}


def count_rows(csv_path):
    with open(csv_path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1       # minus header


def load(dataset, csv_path):
    cfg = DATASETS[dataset]
    csv_path = Path(csv_path).resolve()
    staged_name = csv_path.name + ".gz"
    stage = f"@MF_DB.BRONZE.RAW_STAGE/{cfg['subdir']}/"
    table = f"MF_DB.BRONZE.{cfg['table']}"
    step = f"load_{dataset}_bronze"
    run_id = uuid.uuid4().hex[:12]
    source_rows = count_rows(csv_path)

    with get_connection() as conn:
        cur = conn.cursor()
        try:
            log_step(cur, run_id, step, "STARTED", rows_in=source_rows)

            cur.execute(f"PUT file://{csv_path.as_posix()} {stage} AUTO_COMPRESS=TRUE OVERWRITE=FALSE")
            print("PUT:", cur.fetchall())

            cols = ", ".join(cfg["columns"] + ["FILE_NAME", "RUN_ID"])
            sel = ", ".join(cfg["exprs"] + [f"'{csv_path.name}'", f"'{run_id}'"])
            cur.execute(f"""
                COPY INTO {table} ({cols})
                FROM (SELECT {sel} FROM {stage})
                FILES = ('{staged_name}')
                FILE_FORMAT = (FORMAT_NAME = 'MF_DB.BRONZE.CSV_FMT')
                ON_ERROR = 'ABORT_STATEMENT'
            """)
            print("COPY:", cur.fetchall())

            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE FILE_NAME = %s", (csv_path.name,))
            loaded = cur.fetchone()[0]
            status = "SUCCESS" if loaded == source_rows else "FAILED"
            log_step(cur, run_id, step, status, rows_in=source_rows, rows_out=loaded,
                     message=f"file={csv_path.name}")
            print(f"{status}: CSV rows={source_rows}, rows in {cfg['table']} for this file={loaded}")
        except Exception as e:
            log_step(cur, run_id, step, "FAILED", message=str(e)[:500])
            raise


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, choices=list(DATASETS))
    ap.add_argument("--csv", required=True)
    a = ap.parse_args()
    load(a.dataset, a.csv)