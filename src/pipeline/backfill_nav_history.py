
import logging
import uuid
import time

from src.load.sf_conn import get_connection
from src.extract.fetch_nav_history_api import fetch_scheme_nav
from src.load.load_nav_history_api import load_nav_history_api


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def run_backfill():

    run_id = str(uuid.uuid4())
    start_time = time.time()

    connection = None
    cursor = None

    total_fetched = 0
    total_loaded = 0
    skipped_schemes = 0

    try:
        logger.info("========== NAV HISTORY BACKFILL STARTED ==========")
        logger.info("Run ID: %s", run_id)

        connection = get_connection()
        connection.autocommit(False)
        cursor = connection.cursor()

        logger.info("Snowflake connection established")

        # Step 1: Fetch scheme codes and their ISIN mappings
        cursor.execute("""
            SELECT
                SCHEME_CODE,
                ISIN,
                ISIN_ROLE
            FROM MF_DB.SILVER.SCHEME_ISIN_BRIDGE
            WHERE SCHEME_CODE IS NOT NULL
              AND ISIN IS NOT NULL
        """)

        bridge_data = cursor.fetchall()

        scheme_mapping = {}

        for scheme_code, isin, role in bridge_data:
            scheme_mapping.setdefault(int(scheme_code), []).append(
                (isin, role)
            )

        # Find schemes that already have successfully loaded records
        cursor.execute("""
            SELECT DISTINCT TRY_TO_NUMBER(SCHEME_CODE)
            FROM MF_DB.BRONZE.NAV_HISTORY_API_RAW
            WHERE SCHEME_CODE IS NOT NULL
        """)

        loaded_scheme_codes = {
            int(row[0])
            for row in cursor.fetchall()
            if row[0] is not None
        }

        # Process only schemes not already present in Bronze
        scheme_codes = [
            code for code in scheme_mapping.keys()
            if code not in loaded_scheme_codes
        ]

        logger.info("Already loaded schemes: %s", len(loaded_scheme_codes))
        logger.info("Remaining schemes to process: %s", len(scheme_codes))
        
        logger.info("Unique scheme codes found: %s", len(scheme_codes))

        # Step 2: Fetch NAV history from MFAPI
        all_records = []

        for index, scheme_code in enumerate(scheme_codes, start=1):

            logger.info(
                "Processing scheme %s of %s: %s",
                index,
                len(scheme_codes),
                scheme_code
            )

            records = fetch_scheme_nav(
                scheme_code=scheme_code,
                bridge_rows=scheme_mapping[scheme_code]
            )

            if not records:
                skipped_schemes += 1
                continue

            all_records.extend(records)
            total_fetched += len(records)

            # Small delay to avoid overwhelming the API
            time.sleep(0.15)

            # Load periodically to limit memory usage
            if len(all_records) >= 5000:
                loaded = load_nav_history_api(cursor, all_records, run_id)
                total_loaded += loaded

                connection.commit()

                logger.info(
                    "Batch committed successfully. Total records loaded: %s",
                    total_loaded
                )

                all_records.clear()

        # Step 3: Load remaining records
        if all_records:
            loaded = load_nav_history_api(
                cursor,
                all_records,
                run_id
            )
            total_loaded += loaded

        # Step 4: Commit transaction
        connection.commit()

        duration = round(time.time() - start_time, 2)

        logger.info("========== BACKFILL COMPLETED ==========")
        logger.info("Run ID: %s", run_id)
        logger.info("Total fetched: %s", total_fetched)
        logger.info("Total loaded: %s", total_loaded)
        logger.info("Skipped schemes: %s", skipped_schemes)
        logger.info("Duration: %s seconds", duration)

    except Exception:
        if connection:
            try:
                connection.rollback()
            except Exception:
                logger.warning(
                    "Rollback failed because Snowflake connection is unavailable."
                )

        logger.exception("NAV backfill failed.")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


if __name__ == "__main__":
    run_backfill()
