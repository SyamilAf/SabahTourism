"""About the data: sources, quality checks, methodology."""
import pandas as pd
import streamlit as st

from src import ui


def render():
    d = ui.data()
    ui.hero("About", "Behind the numbers",
            "Every figure on this site comes from official publications by the Sabah Tourism Board, the Department of "
            "Statistics Malaysia, MOTAC and NAPIC, and from Google Trends, and is checked against each publication's "
            "own totals.",
            ["<b>STB</b> visitor arrivals", "<b>DOSM</b> tourism satellite account", "<b>MOTAC</b> hotel guests",
             "<b>NAPIC</b> hotel rooms", "<b>Google</b> search trends"])

    ui.section("Sources", "Official publications used")
    src = d["sources"]
    src = src[src["source_code"].isin(d["logs"].loc[d["logs"]["status"] != "failed", "source_code"].unique())]
    for r in src.itertuples():
        with st.container(border=True):
            st.markdown(f"**{r.name}**  \n{r.organisation}  \n<span class='note'>{r.description}  ·  "
                        f"Frequency: {r.frequency}  ·  Last updated: {r.last_success or '-'}</span>",
                        unsafe_allow_html=True)

    ui.section("Quality checks", "Validation results from the latest load",
               "Each report is reconciled with its own published totals before it is used.")
    logs = d["logs"]
    ok = logs[logs["status"].isin(["success", "no_change"]) & logs["message"].str.contains("check:", na=False)]
    ok = ok.assign(file=ok["message"].str.split(":").str[0])
    latest = ok.sort_values("id").groupby(["source_code", "file"]).tail(1)
    rows = []
    for r in latest.itertuples():
        for part in str(r.message).split("; "):
            if part.startswith("check:"):
                rows.append({"Source": r.source_code.replace("_WEB", "").replace("_", " ").title()
                             .replace("Stb", "STB").replace("Dosm Rtsa", "DOSM RTSA"),
                             "File": r.file, "Check": part.replace("check: ", "").rsplit(" ", 1)[0],
                             "Result": "✅ Passed" if part.endswith("OK") else "⚠️ " + part.rsplit(" ", 1)[-1]})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    ui.section("Method", "How to read the figures")
    st.markdown("""
- **Visitor arrivals** count arrivals to Sabah recorded by the Immigration Department (gross). *Malaysian
  visitors* are Malaysians arriving from outside Sabah; the latest months are **preliminary** and may be revised.
- **Hotel guests** are hotel occupants (check-ins) reported to MOTAC. One visitor can check in to more than one
  hotel, and Sabah residents also stay in hotels, so guests are higher than arrivals.
- **Room supply** is the number of hotels and rooms registered with NAPIC, by star / orchid rating and location.
- **Domestic tourism** (DOSM household survey) covers all Malaysians travelling in Sabah, including Sabah
  residents, so it is much larger than STB arrival counts.
- **Search interest** (Google Trends) is a relative index, 0-100: 100 is the month with the highest share of
  Malaysian Google searches about Sabah as a tourist destination in the chosen period. It shows what people look
  for and when, not how many people searched. Each export is kept as its own snapshot because Google rescales it.
- **Growth** for a partial year is always compared with the **same months** of the previous year.
- **Projections** are clearly marked (hatched bars) and explained next to each chart.
""")
    ui.footer(d)


render()
