import argparse
import uuid
from pathlib import Path

from src.load.load_bronze import load as load_bronze
from src.load.load_navall import log_step
from src.load.sf_conn import get_connection

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"

SQL_FILES = {
    "silver": ["02_silver_navall_scheme.sql", "03_silver_nav_history.sql"],
    "gold":   ["05_gold.sql"],
}


def run_sql_file(cur, path):
    """Run every statement in a .sql file, one by one."""
    sql_text = Path(path).read_text(encoding="utf-8")
    # remove comment-only lines so they don't confuse the splitter
    sql_text = "\n".join(l for l in sql_text.splitlines() if not l.strip().startswith("--"))
    for stmt in sql_text.split(";"):
        if stmt.strip():
            cur.execute(stmt)


def refresh(layer):
    run_id = uuid.uuid4().hex[:12]
    step = f"refresh_{layer}"
    with get_connection() as conn:
        cur = conn.cursor()
        try:
            log_step(cur, run_id, step, "STARTED")
            for name in SQL_FILES[layer]:
                run_sql_file(cur, SQL_DIR / name)
            log_step(cur, run_id, step, "SUCCESS")
            print(f"{layer.upper()} refreshed")
        except Exception as e:
            log_step(cur, run_id, step, "FAILED", message=str(e)[:500])
            raise


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="monthly NAV history CSV; skip to only refresh Silver and Gold")
    a = ap.parse_args()

    if a.csv:
        print("Loading BRONZE...")
        load_bronze("history", a.csv)
    else:
        print("No --csv given, skipping Bronze")

    print("Refreshing SILVER...")
    refresh("silver")
    print("Refreshing GOLD...")
    refresh("gold")
    print("PIPELINE COMPLETE")