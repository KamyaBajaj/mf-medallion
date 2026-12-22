"""Download AMFI NAVAll.txt and report the NAV date it contains."""
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import requests

URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
RAW_DIR = Path("data/raw")


@dataclass
class Fetched:
    path: Path
    nav_as_of: date | None


def fetch_navall() -> Fetched:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    resp = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    raw = resp.content
    text = raw.decode("utf-8", errors="replace")

    counts = Counter()
    for line in text.splitlines():
        m = re.search(r"(\d{2}-[A-Za-z]{3}-\d{4})\s*$", line.strip())
        if m:
            counts[m.group(1)] += 1
    nav_date = None
    if counts:
        nav_date = datetime.strptime(counts.most_common(1)[0][0], "%d-%b-%Y").date()

    stamp = nav_date or date.today()
    path = RAW_DIR / f"NAVAll_{stamp}.txt"
    path.write_bytes(raw)
    return Fetched(path=path, nav_as_of=nav_date)
