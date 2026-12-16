"""Simple daily pipeline: download NAVAll.txt -> Bronze -> Silver -> Gold.

Run:  python run_daily_simple.py
Schedule: GitHub Actions / cron, once a night.
"""
import datetime as dt
import pathlib

import requests

from src.extract.parse_navall import parse_navall   # existing parser
from run_pipeline import load_bronze, refresh       # existing functions

URL = "https://www.amfiindia.com/spages/NAVAll.txt"


def download_navall() -> pathlib.Path:
    """Step 1: get today's file from AMFI and keep a dated copy."""
    resp = requests.get(URL, timeout=60)
    resp.raise_for_status()
    path = pathlib.Path("data/raw") / f"NAVAll_{dt.date.today()}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(resp.content)
    return path


def main():
    print("1. Downloading NAVAll.txt ...")
    path = download_navall()

    print("2. Loading BRONZE (raw data) ...")
    load_bronze("navall", path)

    print("3. Refreshing SILVER (cleaned) ...")
    refresh("silver")

    print("4. Refreshing GOLD (business-ready) ...")
    refresh("gold")

    print("PIPELINE COMPLETE")


if __name__ == "__main__":
    main()