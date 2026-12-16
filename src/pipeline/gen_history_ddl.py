from pathlib import Path

cols = ",\n  ".join(f"D{i:02d} STRING" for i in range(1, 32))

ddl = f"""CREATE TABLE IF NOT EXISTS MF_DB.BRONZE.NAV_HISTORY_WIDE_RAW (
  ISIN STRING, NAV_YEAR STRING, NAV_MONTH STRING,
  {cols},
  CREATED_AT STRING, UPDATED_AT STRING,
  FILE_NAME STRING, LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(), RUN_ID STRING
);
"""

out = Path("sql/01_bronze_nav_history.sql")
out.write_text(ddl)
print(f"Wrote {out}")