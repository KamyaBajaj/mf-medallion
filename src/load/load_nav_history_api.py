
import logging

logger = logging.getLogger(__name__)

BRONZE_TABLE = "MF_DB.BRONZE.NAV_HISTORY_API_RAW"


def load_nav_history_api(cursor, records, run_id):
    """
    Insert API NAV records into the Bronze table in batches.
    """

    if not records:
        logger.info("No API NAV records available for loading.")
        return 0

    insert_sql = f"""
        INSERT INTO {BRONZE_TABLE} (
            SCHEME_CODE,
            ISIN,
            SCHEME_NAME,
            NAV_DATE,
            NAV,
            RUN_ID,
            SOURCE
        )
        VALUES (%s, %s, %s, %s, %s, %s, 'MFAPI')
    """

    batch_size = 1000
    total_loaded = 0

    for start in range(0, len(records), batch_size):

        batch = records[start:start + batch_size]

        values = [
            (
                row["scheme_code"],
                row["isin"],
                row["scheme_name"],
                row["nav_date"],
                row["nav"],
                run_id
            )
            for row in batch
        ]

        cursor.executemany(insert_sql, values)

        total_loaded += len(batch)

        logger.info(
            "Loaded batch: %s records | Total: %s",
            len(batch),
            total_loaded
        )

    logger.info(
        "Bronze API load completed. Total records: %s",
        total_loaded
    )

    return total_loaded
