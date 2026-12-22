import snowflake.connector, os
from dotenv import load_dotenv

load_dotenv(override=True)

c = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
)
cur = c.cursor()
print(cur.execute("SELECT CURRENT_ACCOUNT(), CURRENT_REGION(), CURRENT_ROLE(), CURRENT_USER()").fetchone())
print(cur.execute("SELECT COUNT(*) FROM MF_DB.BRONZE.AMFI_SCHEME_RAW").fetchone())
