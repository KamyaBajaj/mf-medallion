import re
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional

import requests


API_URL = "https://api.mfapi.in/mf"
START_DATE = "30-10-2026"
END_DATE = datetime.today().strftime("%d-%m-%Y")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def identify_isin(meta: dict, bridge_rows: list) -> Optional[str]:

    scheme_name = (meta.get("scheme_name") or "").lower()

    # Normalize the name by removing spaces, hyphens and special characters
    normalized_name = re.sub(r"[^a-z0-9]", "", scheme_name)

    if "reinvestment" in normalized_name:
        target_isin = meta.get("isin_div_reinvestment")
        target_role = "REINVESTMENT"

    elif "growth" in normalized_name:
        target_isin = meta.get("isin_growth")
        target_role = "PAYOUT_GROWTH"

    else:
        logger.warning(
            "Cannot confidently identify ISIN for scheme: %s",
            scheme_name
        )
        return None

    for bridge_isin, bridge_role in bridge_rows:
        if bridge_isin == target_isin and bridge_role == target_role:
            return bridge_isin

    logger.warning(
        "ISIN not found in bridge. Scheme: %s, Target ISIN: %s",
        scheme_name,
        target_isin
    )

    return None


def fetch_scheme_nav(
    scheme_code: int,
    bridge_rows: list,
    start_date: str = START_DATE,
    end_date: str = END_DATE
) -> List[Dict]:

    url = f"{API_URL}/{scheme_code}"

    start_date_obj = datetime.strptime(start_date, "%d-%m-%Y").date()
    end_date_obj = datetime.strptime(end_date, "%d-%m-%Y").date()

    params = {
        "startDate": start_date_obj.strftime("%Y-%m-%d"),
        "endDate": end_date_obj.strftime("%Y-%m-%d")
    }

    for attempt in range(1, 4):
        try:
            response = requests.get(
                url,
                params=params,
                timeout=30
            )

            response.raise_for_status()
            payload = response.json()

            meta = payload.get("meta", {})
            nav_data = payload.get("data", [])

            if not nav_data:
                logger.info("No NAV data for scheme %s", scheme_code)
                return []

            isin = identify_isin(meta, bridge_rows)

            if not isin:
                logger.warning(
                    "Skipping scheme %s due to uncertain ISIN mapping",
                    scheme_code
                )
                return []

            records = []

            for item in nav_data:
                try:
                    nav_date = datetime.strptime(
                        item["date"], "%d-%m-%Y"
                    ).date()

                    nav_value = float(item["nav"])
                    # Enforce the requested date range locally
                    if nav_date < start_date_obj or nav_date > end_date_obj:
                        continue
                    if nav_value <= 0:
                        continue

                    records.append({
                        "scheme_code": str(scheme_code),
                        "isin": isin,
                        "scheme_name": meta.get("scheme_name"),
                        "nav_date": nav_date,
                        "nav": nav_value
                    })

                except (ValueError, KeyError, TypeError):
                    logger.warning(
                        "Invalid NAV record for scheme %s: %s",
                        scheme_code,
                        item
                    )

            logger.info(
                "Scheme %s: fetched %s records for ISIN %s",
                scheme_code,
                len(records),
                isin
            )

            return records

        except (requests.RequestException, ValueError) as exc:
            logger.warning(
                "Attempt %s failed for scheme %s: %s",
                attempt,
                scheme_code,
                exc
            )

            if attempt < 3:
                time.sleep(attempt * 2)

    logger.error("Failed to fetch scheme %s", scheme_code)
    return []
