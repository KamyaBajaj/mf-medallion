import argparse
import json
from pathlib import Path

import pandas as pd

SCHEME_COLS = ["id", "isin", "url", "scheme_name", "data", "created_at", "updated_at"]
HISTORY_COLS = (["isin", "nav_year", "nav_month"]
                + [f"d{i:02d}" for i in range(1, 32)]
                + ["created_at", "updated_at"])


def is_valid_json(s):
    try:
        json.loads(s)
        return True
    except (TypeError, ValueError):
        return False


def convert(input_path, kind, out_dir):
    cols = SCHEME_COLS if kind == "scheme" else HISTORY_COLS
    df = pd.read_excel(input_path, dtype=str)

    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing expected columns: {missing}")
    df = df[cols].copy()

    rejects = None
    if kind == "scheme":
        ok = df["data"].apply(is_valid_json)      # catches blobs cut off by Excel's cell limit
        rejects, df = df[~ok], df[ok]

    src = Path(input_path)
    df["file_name"] = src.name

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{kind}_{src.stem.lower()}.csv"
    df.to_csv(out, index=False)                    # csv module quoting keeps JSON intact

    if rejects is not None and len(rejects):
        rej_dir = Path("data/rejects")
        rej_dir.mkdir(parents=True, exist_ok=True)
        rejects.to_csv(rej_dir / f"{kind}_{src.stem.lower()}_bad_json.csv", index=False)

    print(f"{kind}: wrote {len(df)} rows to {out} | rejected: {0 if rejects is None else len(rejects)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--kind", required=True, choices=["scheme", "history"])
    ap.add_argument("--out-dir", default="data/processed")
    a = ap.parse_args()
    convert(a.input, a.kind, a.out_dir)