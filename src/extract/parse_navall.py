import argparse
import csv
from datetime import date
from pathlib import Path

COLUMNS = [
    "scheme_code", "isin_payout_growth", "isin_reinvestment", "scheme_name",
    "plan", "option", "nav", "nav_date", "amc_name", "category_header",
    "file_name", "file_date",
]


def parse_navall(path):
    """Return (rows, bad_lines). Each row has 10 values: the 8 source fields + amc + category."""
    amc = category = None
    rows, bad = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line_no, line in enumerate(f, start=1):
            s = line.strip()
            if not s or s.startswith("Scheme Code"):
                continue
            if ";" not in s:                      # section header line
                if "Schemes(" in s:
                    category = s
                else:
                    amc = s
                continue
            parts = [p.strip() for p in s.split(";")]
            if len(parts) != 8:
                bad.append(f"{line_no}: {s}")     # keep malformed lines for review
                continue
            rows.append(parts + [amc, category])
    return rows, bad


def main():
    ap = argparse.ArgumentParser(description="Flatten AMFI NAVAll.txt into a CSV")
    ap.add_argument("--input", required=True)
    ap.add_argument("--file-date", default=date.today().isoformat(),
                    help="Date the file was downloaded/represents (YYYY-MM-DD)")
    ap.add_argument("--out-dir", default="data/processed")
    args = ap.parse_args()

    rows, bad = parse_navall(args.input)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"navall_{args.file_date}.csv"
    file_name = Path(args.input).name

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow(r + [file_name, args.file_date])

    if bad:
        rej = Path("data/rejects")
        rej.mkdir(parents=True, exist_ok=True)
        (rej / f"navall_{args.file_date}_bad_lines.txt").write_text("\n".join(bad), encoding="utf-8")

    print(f"Parsed rows: {len(rows)} | Malformed lines: {len(bad)} | Output: {out_path}")


if __name__ == "__main__":
    main()