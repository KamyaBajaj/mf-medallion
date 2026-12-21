import snowflake.connector, os
from dotenv import load_dotenv

load_dotenv()

conn = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
)
cur = conn.cursor()

for t in ["nav_history_mfapi", "amfi_scheme_raw", "navall_raw"]:
    os.makedirs(f"export/{t}", exist_ok=True)
    cur.execute(f"GET @MF_DB.PUBLIC.EXPORT_STAGE/{t}/ file://./export/{t}/")
    print(t, "downloaded", len(cur.fetchall()), "files")
print("DONE")
