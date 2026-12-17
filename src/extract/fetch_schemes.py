"""Download the AMFI scheme list and save it as a clean CSV for Bronze.

Run from the project root:  python -m src.extract.fetch_schemes
"""
import csv
import io
import sys
import time
from datetime import date
from pathlib import Path

import requests

URL = "https://portal.amfiindia.com/DownloadSchemeData_Po.aspx?mf=0"
COLUMNS = [
    "AMC", "CODE", "SCHEME_NAME", "SCHEME_TYPE", "SCHEME_CATEGORY",
    "SCHEME_NAV_NAME", "SCHEME_MIN_AMOUNT", "LAUNCH_DATE", "CLOSURE_DATE",
    "ISIN_RAW",
]


def download(url: str = URL, attempts: int = 3) -> str:
    """Download the file, retrying with a longer wait after each failure."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            return response.text
        except requests.RequestException as error:
            print(f"Attempt {attempt} failed: {error}")
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)


def parse(text: str) -> tuple[list[list[str]], list[list[str]]]:
    """Split the CSV text into good rows and bad rows."""
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    header = [h.strip().upper() for h in next(reader, [])]
    if len(header) != len(COLUMNS) or header[:2] != ["AMC", "CODE"]:
        raise ValueError(f"Unexpected header, AMFI format may have changed: {header}")

    good, bad = [], []
    for row in reader:
        if not any(value.strip() for value in row):
            continue
        row = [value.strip() for value in row]
        if len(row) == len(COLUMNS) and row[1].isdigit():
            good.append(row)
        else:
            bad.append(row)
    return good, bad


def main() -> None:
    good, bad = parse(download())
    if not good:
        sys.exit("No scheme rows found. Stopping so Bronze is not loaded with nothing.")

    out = Path("data/processed") / f"schemes_{date.today():%Y-%m-%d}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(good)

    print(f"Saved {len(good)} schemes to {out}. Bad rows: {len(bad)}")
    for row in bad[:5]:
        print("  bad:", row)


if __name__ == "__main__":
    main()