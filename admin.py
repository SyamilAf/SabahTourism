# =============================================================================
# Group <No.> - Big Data Analytics Assignment (KP44702) - Topic 10: Tourism Analytics in Sabah
# ADMIN CONSOLE (backend). Run:  streamlit run admin.py --server.port 8502
# =============================================================================
"""Backend console for data management. Not part of the public website."""
import pandas as pd
import streamlit as st

import config
from src import database, pipeline, scheduler

st.set_page_config(page_title="Sabah Tourism - Admin", page_icon="🔐", layout="wide")
database.init_db()

# ---- login -------------------------------------------------------------------------
if not st.session_state.get("admin_ok"):
    st.title("🔐 Sabah Tourism Analytics - Admin console")
    with st.form("login"):
        pw = st.text_input("Admin password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            if pw == config.ADMIN_PASSWORD:
                st.session_state["admin_ok"] = True
                st.rerun()
            st.error("Wrong password.")
    st.caption("Default password is set in config.py (ADMIN_PASSWORD) or the SABAH_ADMIN_PASSWORD environment variable.")
    st.stop()

c1, c2 = st.columns([4, 1])
c1.title("🔐 Admin console")
c1.caption("Backend for data collection, validation and loading. Changes appear on the public website "
           "automatically (refresh the page).")
if c2.button("Sign out"):
    st.session_state["admin_ok"] = False
    st.rerun()

TABLES = ["tourism_arrivals", "annual_arrivals", "hotel_supply", "hotel_guests", "tourism_indicators",
          "search_interest", "search_queries", "search_regions", "domestic_tourism", "data_sources", "update_logs",
          "data_revisions"]
counts = {t: int(database.query(f"SELECT COUNT(*) n FROM {t}")["n"][0]) for t in TABLES}
cols = st.columns(8)
for col, t in zip(cols, TABLES[:8]):
    col.metric(t.replace("_", " ").title(), f"{counts[t]:,} rows")


def show_result(r: dict) -> None:
    s = r.get("stats", {})
    text = (f"**{r['source']}** · {r['status']} · inserted {s.get('inserted', 0)}, updated {s.get('updated', 0)}, "
            f"skipped {s.get('skipped', 0)}, rejected {s.get('rejected', 0)}")
    (st.error if r["status"] == "failed" else st.success)(text)
    with st.expander("Details / validation checks"):
        for part in str(r["message"]).split("; "):
            st.markdown(("✅ " if part.endswith("OK") else "⚠️ " if "MISMATCH" in part else "• ") + part)
    if r.get("rejected"):
        st.dataframe(pd.DataFrame([{**row, "reason": why} for row, why in r["rejected"]]), width="stretch")


tab_update, tab_upload, tab_logs, tab_data, tab_sources = st.tabs(
    ["🔄 Update data", "📤 Upload files", "📜 Update history", "🗄️ Browse database", "🌐 Data sources"])

with tab_update:
    st.subheader("Automatic & manual updates")
    st.markdown(f"Automatic schedule: day **{config.SCHEDULE['day']}** of every month at "
                f"**{config.SCHEDULE['hour']}:{config.SCHEDULE['minute'].zfill(2)}** ({config.SCHEDULER_TIMEZONE}). "
                f"Next run: **{scheduler.next_scheduled_run()}**. The scheduler runs inside the website server "
                f"process (or separately with `python manage.py scheduler`).")
    c1, c2 = st.columns(2)
    if c1.button("🔄 Collect from official sources now", type="primary", width="stretch",
                 help="STB statistics page (PDF reports) and the DOSM data.gov.my API"):
        with st.spinner("Collecting..."):
            for r in pipeline.run_all(trigger="manual"):
                show_result(r)
    files = pipeline.official_files()
    if c2.button(f"📂 Load data/official folder ({len(files)} files)", width="stretch", disabled=not files):
        with st.spinner("Parsing and validating reports..."):
            for r in pipeline.ingest_folder():
                show_result(r)
    st.caption("Files in data/official: " + (", ".join(f.name for f in files) or "none"))

with tab_upload:
    st.subheader("Upload official files")
    st.markdown(
        "- **STB PDF** *Sabah : Visitor Arrivals By Nationality <year>* - monthly arrivals by nationality, plus the "
        "previous year's comparison columns\n"
        "- **DOSM PDF** *Regional Tourism Satellite Account (RTSA) Sabah <year>* - hotels & rooms, hotel guests, "
        "domestic tourism, length of stay, spending, annual arrivals\n"
        "- **Google Trends CSV** (time series, by region, top / rising related searches) - detected automatically\n"
        "- **CSV / Excel** - arrivals (`year, month, country, arrivals`, or `country, Jan..Dec`) or domestic tourism\n\n"
        "PDF type is detected automatically. Each file is validated against its own totals; a copy of the original is "
        "kept in `data/raw/`. Tick *also save to data/official* so the file is reloaded on a fresh install.")
    dataset = st.radio("CSV/Excel content", ["Visitor arrivals", "Domestic tourism (annual)"], horizontal=True)
    keep = st.checkbox("Also save to data/official", value=True)
    ups = st.file_uploader("Files", type=["pdf", "csv", "xlsx", "xls"], accept_multiple_files=True)
    if ups and st.button("Validate and load", type="primary"):
        for up in ups:
            with st.spinner(f"Processing {up.name}..."):
                r = pipeline.ingest_upload(up.getvalue(), up.name,
                                           "arrivals" if dataset == "Visitor arrivals" else "domestic")
            show_result(r)
            if keep and r["status"] != "failed":
                (config.OFFICIAL_DIR / up.name).write_bytes(up.getvalue())

with tab_logs:
    st.subheader("Update history")
    logs = database.load_logs(300)
    icon = {"success": "✅ success", "no_change": "➖ no change", "failed": "❌ failed", "running": "⏳ running"}
    logs["status"] = logs["status"].map(icon)
    st.dataframe(logs, hide_index=True, width="stretch")
    rev = database.load_revisions()
    st.subheader(f"Revised figures (history preserved): {len(rev)}")
    st.dataframe(rev, hide_index=True, width="stretch")

with tab_data:
    t = st.selectbox("Table", TABLES)
    df = database.query(f"SELECT * FROM {t}")
    st.caption(f"{len(df):,} rows")
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button(f"Download {t}.csv", df.to_csv(index=False).encode(), f"{t}.csv")

with tab_sources:
    st.dataframe(database.load_sources(), hide_index=True, width="stretch",
                 column_config={"url": st.column_config.LinkColumn("URL")})
