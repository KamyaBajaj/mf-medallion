"""FundScope: search mutual funds by name or ISIN and open a fund's page.

Run from the project root:  python -m streamlit run src/ui/app.py
"""
import pandas as pd
import streamlit as st

from src.load.sf_conn import get_connection

GREEN, RED, GREY = "#00b386", "#eb5b3c", "#7c7e8c"
PAGE = 20

st.set_page_config(page_title="FundScope", page_icon="📈", layout="centered")
st.markdown(f"""
<style>
.block-container {{ max-width: 860px; padding-top: 2rem; }}
.brand {{ font-size: 1.6rem; font-weight: 700; color: {GREEN}; margin-bottom: .2rem; }}
.sub {{ color: {GREY}; margin-bottom: 1rem; }}
.fund {{ font-weight: 600; font-size: 1.02rem; }}
.meta {{ color: {GREY}; font-size: .85rem; }}
.big {{ font-size: 2rem; font-weight: 700; }}
.label {{ color: {GREY}; font-size: .8rem; }}
.value {{ font-size: 1.15rem; font-weight: 600; }}
.chip {{ display:inline-block; padding: 2px 10px; margin-right: 6px; border-radius: 12px;
         background: #eef1f4; color: #44475a; font-size: .78rem; }}
.chip.ok {{ background: #e5f7f2; color: {GREEN}; }}
.chip.warn {{ background: #fdeeea; color: {RED}; }}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=600, show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params or None)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])


def pct(value) -> str:
    if value is None or pd.isna(value):
        return f'<span style="color:{GREY}">N/A</span>'
    value = float(value)
    return f'<span style="color:{GREEN if value >= 0 else RED}">{value:+.2f}%</span>'


def plan_option(name: str) -> tuple[str, str]:
    n = (name or "").lower()
    plan = "Direct" if "direct" in n else "Regular" if "regular" in n else "Other"
    option = "IDCW" if ("idcw" in n or "dividend" in n) else "Growth" if "growth" in n else "Other"
    return plan, option


def open_fund(isin: str) -> None:
    st.query_params["isin"] = isin
    st.rerun()


def search(text: str, category: str, amc: str, sort: str, limit: int) -> pd.DataFrame:
    where, params = ["1 = 1"], []
    for word in text.split():
        where.append("(l.SCHEME_NAME ILIKE %s OR l.ISIN ILIKE %s)")
        params += [f"%{word}%", f"%{word}%"]
    if category != "All":
        where.append("l.CATEGORY = %s")
        params.append(category)
    if amc != "All":
        where.append("l.AMC_NAME = %s")
        params.append(amc)
    order = ("r.RETURN_1Y_PCT DESC NULLS LAST, l.SCHEME_NAME" if sort == "1 year return"
             else "l.SCHEME_NAME")
    return query(f"""
        SELECT l.ISIN, l.SCHEME_NAME, l.AMC_NAME, l.CATEGORY, l.LATEST_NAV,
               l.LATEST_NAV_DATE, l.IS_STALE, r.RETURN_1Y_PCT
        FROM MF_DB.GOLD_DBT.LATEST_NAV l
        LEFT JOIN MF_DB.GOLD_DBT.SCHEME_RETURNS r ON r.ISIN = l.ISIN
        WHERE {' AND '.join(where)} ORDER BY {order} LIMIT {int(limit)}
    """, tuple(params))


def home() -> None:
    st.markdown('<div class="brand">FundScope</div>'
                '<div class="sub">Search mutual funds by name or ISIN</div>', unsafe_allow_html=True)
    text = st.text_input("Search", placeholder="Try: ICICI energy direct growth, or INF109KC12W6",
                         label_visibility="collapsed")
    categories = query("SELECT DISTINCT CATEGORY FROM MF_DB.GOLD_DBT.LATEST_NAV "
                       "WHERE CATEGORY IS NOT NULL ORDER BY 1").CATEGORY.tolist()
    amcs = query("SELECT DISTINCT AMC_NAME FROM MF_DB.GOLD_DBT.LATEST_NAV "
                 "WHERE AMC_NAME IS NOT NULL ORDER BY 1").AMC_NAME.tolist()
    c1, c2, c3 = st.columns(3)
    category = c1.selectbox("Category", ["All"] + categories)
    amc = c2.selectbox("AMC", ["All"] + amcs)
    sort = c3.selectbox("Sort by", ["1 year return", "Name"])

    limit = st.session_state.get("limit", PAGE)
    results = search(text, category, amc, sort, limit)
    if results.empty:
        st.info("No fund matches. Try fewer words or clear the filters.")
        return

    for row in results.itertuples():
        with st.container(border=True):
            left, nav, ret, go = st.columns([5, 2, 2, 1.4], vertical_alignment="center")
            left.markdown(f'<div class="fund">{row.SCHEME_NAME}</div>'
                          f'<div class="meta">{row.AMC_NAME} · {row.CATEGORY}</div>', unsafe_allow_html=True)
            nav.markdown(f'<div class="label">NAV</div><div class="value">₹{float(row.LATEST_NAV):,.2f}</div>',
                         unsafe_allow_html=True)
            ret.markdown(f'<div class="label">1Y return</div><div class="value">{pct(row.RETURN_1Y_PCT)}</div>',
                         unsafe_allow_html=True)
            if go.button("View", key=f"go_{row.ISIN}"):
                open_fund(row.ISIN)
    if len(results) >= limit and st.button("Show more funds"):
        st.session_state["limit"] = limit + PAGE
        st.rerun()


def stat(column, label: str, html: str) -> None:
    with column.container(border=True):
        st.markdown(f'<div class="label">{label}</div><div class="value">{html}</div>',
                    unsafe_allow_html=True)


def detail(isin: str) -> None:
    if st.button("← Back to search"):
        st.query_params.clear()
        st.rerun()
    info = query("""
        SELECT l.*, d.SCHEME_TYPE, d.LAUNCH_DATE
        FROM MF_DB.GOLD_DBT.LATEST_NAV l
        LEFT JOIN MF_DB.GOLD_DBT.DIM_SCHEME d ON d.ISIN = l.ISIN
        WHERE l.ISIN = %s""", (isin,))
    if info.empty:
        st.warning(f"No fund found for ISIN {isin}.")
        return
    fund = info.iloc[0]
    plan, option = plan_option(fund.SCHEME_NAME)

    st.markdown(f'<div class="fund" style="font-size:1.4rem">{fund.SCHEME_NAME}</div>'
                f'<div class="meta">{fund.AMC_NAME}</div>', unsafe_allow_html=True)
    status = ('<span class="chip warn">No recent NAV</span>' if fund.IS_STALE
              else '<span class="chip ok">Active</span>')
    st.markdown(f'<span class="chip">{fund.CATEGORY}</span><span class="chip">{plan} plan</span>'
                f'<span class="chip">{option}</span>{status}', unsafe_allow_html=True)
    st.markdown(f'<div class="big">₹{float(fund.LATEST_NAV):,.4f}</div>'
                f'<div class="label">NAV as on {fund.LATEST_NAV_DATE}</div>', unsafe_allow_html=True)

    returns = query("SELECT * FROM MF_DB.GOLD_DBT.SCHEME_RETURNS WHERE ISIN = %s", (isin,))
    st.markdown("#### Returns")
    values = returns.iloc[0, 1:6].tolist() if not returns.empty else [None] * 5
    for column, label, value in zip(st.columns(5), ["1M", "3M", "1Y", "3Y a.a.", "5Y a.a."], values):
        stat(column, label, pct(value))
    if returns.empty:
        st.caption("Returns are shown only for funds with a recent NAV. "
                   "Periods longer than the fund's age show N/A.")

    history = query("SELECT NAV_DATE, NAV FROM MF_DB.GOLD_DBT.FACT_NAV WHERE ISIN = %s "
                    "ORDER BY NAV_DATE", (isin,))
    if not history.empty:
        history["NAV"] = history.NAV.astype(float)
        history["NAV_DATE"] = pd.to_datetime(history.NAV_DATE)
        span = st.radio("Range", ["1M", "6M", "1Y", "3Y", "5Y", "MAX"], index=2,
                        horizontal=True, label_visibility="collapsed")
        months = {"1M": 1, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60}.get(span)
        if months:
            history = history[history.NAV_DATE >= history.NAV_DATE.max() - pd.DateOffset(months=months)]
        st.line_chart(history, x="NAV_DATE", y="NAV", color=GREEN)

    st.markdown("#### Fund details")
    rows = [("ISIN", fund.ISIN), ("AMFI scheme code", fund.SCHEME_CODE), ("AMC", fund.AMC_NAME),
            ("Category", fund.CATEGORY), ("Type", fund.SCHEME_TYPE), ("Launch date", fund.LAUNCH_DATE),
            ("Plan", plan), ("Option", option)]
    for left, right in zip(st.columns(2) * 4, rows):
        left.markdown(f'<div class="label">{right[0]}</div><div class="value" style="font-size:1rem">'
                      f'{right[1] if right[1] is not None else "—"}</div>', unsafe_allow_html=True)


def summaries() -> None:
    by = st.radio("Group by", ["AMC", "Category"], horizontal=True)
    table = "AMC_SUMMARY" if by == "AMC" else "CATEGORY_SUMMARY"
    st.dataframe(query(f"SELECT * FROM MF_DB.GOLD_DBT.{table} ORDER BY SCHEMES DESC"), hide_index=True)


selected = st.query_params.get("isin")
if selected:
    detail(selected)
else:
    explore, summary = st.tabs(["Explore funds", "AMC and category summary"])
    with explore:
        home()
    with summary:
        summaries()
