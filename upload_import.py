import snowflake.connector, os
from dotenv import load_dotenv

load_dotenv(override=True)

conn = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
)
cur = conn.cursor()
print(cur.execute("SELECT CURRENT_ACCOUNT()").fetchone())
cur.execute("USE DATABASE MF_DB")
cur.execute("CREATE SCHEMA IF NOT EXISTS PUBLIC")
cur.execute("CREATE STAGE IF NOT EXISTS MF_DB.PUBLIC.IMPORT_STAGE")

tables = {
    "nav_history_mfapi": "MF_DB.BRONZE.NAV_HISTORY_MFAPI",
    "amfi_scheme_raw": "MF_DB.BRONZE.AMFI_SCHEME_RAW",
    "navall_raw": "MF_DB.BRONZE.NAVALL_RAW",
}

for folder, table in tables.items():
    path = os.path.abspath(f"export/{folder}")
    cur.execute(f"PUT file://{path}/*.parquet @MF_DB.PUBLIC.IMPORT_STAGE/{folder}/ AUTO_COMPRESS=FALSE")
    cur.execute(f"""COPY INTO {table}
        FROM @MF_DB.PUBLIC.IMPORT_STAGE/{folder}/
        FILE_FORMAT = (TYPE = PARQUET)
        MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE""")
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    print(table, cur.fetchone()[0], "rows loaded")
print("DONE")
