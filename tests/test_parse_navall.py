from src.extract.parse_navall import parse_navall

SAMPLE = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date

Open Ended Schemes(Debt Scheme - Banking and PSU Fund)

HDFC Mutual Fund

128628;INF179KA1JC4;-;HDFC Banking and PSU Debt Fund;Regular Plan;Growth Option;24.4485;09-Dec-2026
this;line;is;malformed
"""


def test_parse_navall(tmp_path):
    p = tmp_path / "navall.txt"
    p.write_text(SAMPLE, encoding="utf-8")
    rows, bad = parse_navall(p)
    assert len(rows) == 1
    assert rows[0][0] == "128628"
    assert rows[0][8] == "HDFC Mutual Fund"
    assert rows[0][9].startswith("Open Ended Schemes(")
    assert len(bad) == 1