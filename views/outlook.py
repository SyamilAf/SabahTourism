"""Outlook: full-year projection, market momentum and (with enough history) ML forecasting."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from src import analytics, forecasting, ui


@st.cache_data(show_spinner="Training and comparing forecasting models...")
def _scores(version: str, name: str, series: pd.Series):
    return forecasting.evaluate(series)


def render():
    d = ui.data()
    monthly, annual, yearly = d["monthly"], d["annual"], d["yearly"]
    if yearly.empty:
        st.info("No data loaded yet.")
        return
    latest = int(yearly.index.max())
    proj = forecasting.annual_projection(monthly, annual, latest)
    if proj:
        t = proj["Total"]
        ui.hero("Outlook", f"{latest} is on track for {ui.fmt(t['projected'])} visitors",
                f"With {ui.fmt(t['ytd'])} arrivals by {analytics.MONTH_NAMES[proj['months'] - 1]}, Sabah is heading "
                f"{'past' if t['projected'] > t['previous'] else 'towards'} {latest - 1}'s {ui.fmt(t['previous'])}: "
                f"{proj['International']['growth %']:+.1f}% more international and {proj['Domestic']['growth %']:+.1f}% "
                f"more Malaysian visitors.",
                [f"<b>{ui.fmt(t['projected'])}</b> projected arrivals · {latest}", f"<b>{t['growth %']:+.1f}%</b> on {latest - 1}",
                 f"<b>{ui.fmt(proj['International']['projected'])}</b> international visitors"])
    else:
        ui.hero("Outlook", "What's next for Sabah tourism", "The latest year is complete. Projections resume when the "
                "next monthly report is published.", [])

    # ---- full-year projection -------------------------------------------------------
    if proj:
        n = proj["months"]
        ui.section("Full-year projection", f"Where {latest} is heading",
                   f"Based on Jan-{analytics.MONTH_NAMES[n - 1]} {latest} and last year's seasonal pattern.")
        k = st.columns(3)
        for col, vt, label, icon in ((k[0], "Total", "Projected arrivals", "🧳"),
                                     (k[1], "Domestic", "Malaysian visitors", "🇲🇾"),
                                     (k[2], "International", "International visitors", "✈️")):
            ui.kpi(col, f"{label} {latest}", ui.fmt(proj[vt]["projected"]), proj[vt]["growth %"],
                   f"{ui.fmt(proj[vt]['ytd'])} so far · {ui.fmt(proj[vt]['previous'])} in {latest - 1}", icon,
                   f"vs {latest - 1}")
        fig = go.Figure()
        hist = yearly[yearly["Months"] == 12].tail(4)
        for vt, name in (("Domestic", "Malaysian"), ("International", "International")):
            fig.add_bar(x=hist.index.astype(str), y=hist[vt], name=name, marker_color=ui.VT_COLORS[vt],
                        marker_line=dict(width=1, color="white"), hovertemplate="%{y:,.0f}")
            fig.add_bar(x=[f"{latest} so far"], y=[proj[vt]["ytd"]], name=f"{name} so far", showlegend=False,
                        marker_color=ui.VT_COLORS[vt], marker_line=dict(width=1, color="white"),
                        hovertemplate="%{y:,.0f}")
            fig.add_bar(x=[f"{latest} projected"], y=[proj[vt]["projected"]], name=f"{name} projected",
                        showlegend=False, marker=dict(color=ui.VT_COLORS[vt], opacity=0.35, pattern_shape="/",
                                                      line=dict(width=1, color=ui.VT_COLORS[vt])),
                        hovertemplate="%{y:,.0f} (projected)")
        fig.update_layout(barmode="stack", bargap=0.3)
        ui.show(ui.style(fig, 380))
        with st.expander("How is this projected?"):
            st.markdown(
                f"**Seasonal-ratio method.** In {latest - 1}, the first {n} months held "
                f"{1 / proj['Domestic']['ratio'] * 100:.0f}% of Malaysian and "
                f"{1 / proj['International']['ratio'] * 100:.0f}% of international arrivals for the whole year. "
                f"Assuming {latest} follows the same seasonal pattern:\n\n"
                f"`projected = arrivals so far × ({latest - 1} full year ÷ {latest - 1} same months)`\n\n"
                "It is simple and transparent, and it updates every time a new monthly report is loaded.")

        # ---- momentum -------------------------------------------------------------
        ui.section("Momentum", "Markets gaining and losing ground",
                   f"Jan-{analytics.MONTH_NAMES[n - 1]} {latest} vs the same months of {latest - 1}. "
                   "Markets with fewer than 2,000 visitors are hidden.")
        prev = analytics.same_period_previous(monthly, annual, latest)
        if prev is not None:
            cur = monthly[(monthly["year"] == latest) & (monthly["visitor_type"] == "International")] \
                .groupby("country")["arrivals"].sum()
            pc = prev["by_country"].groupby(level=0).sum()
            mo = pd.DataFrame({"now": cur, "before": pc}).dropna()
            mo = mo[(mo["before"] >= 2000) & ~mo.index.str.startswith("Other")]
            mo["change"] = mo["now"] - mo["before"]
            mo["growth"] = mo["change"] / mo["before"] * 100
            mo = mo.sort_values("change")
            fig = go.Figure(go.Bar(x=mo["change"], y=mo.index, orientation="h",
                                   marker_color=np.where(mo["change"] >= 0, ui.C_DOM, ui.C_INTL),
                                   customdata=np.stack([mo["growth"], mo["now"]], axis=1),
                                   text=mo["growth"].map("{:+.0f}%".format), textposition="outside",
                                   hovertemplate="<b>%{y}</b><br>%{x:+,.0f} visitors (%{customdata[0]:+.1f}%)"
                                                 "<br>%{customdata[1]:,.0f} this year<extra></extra>"))
            fig.update_layout(title="Change in visitors vs same period last year")
            ui.show(ui.style(fig, 26 * len(mo) + 120, legend=False, hover="closest"))
            up, down = mo.iloc[-1], mo.iloc[0]
            ui.insight(f"<b>{up.name}</b> added the most visitors ({up['change']:+,.0f}); "
                       f"<b>{down.name}</b> lost the most ({down['change']:+,.0f}). "
                       "Markets growing fast are good candidates for more flights and promotion.", "🎯")

    # ---- ML forecasting -----------------------------------------------------------
    ui.section("Machine-learning forecast", "Monthly arrivals forecast")
    m = analytics.monthly_totals(monthly) if not monthly.empty else pd.DataFrame()
    if len(m) < 36:
        st.info(f"Monthly machine-learning forecasts (Holt-Winters, SARIMAX with a COVID-19 dummy, Random Forest, "
                f"compared against a seasonal-naive baseline) need at least 36 months of monthly data. "
                f"{len(m)} months are available right now, so this section switches on automatically when more "
                f"monthly reports are added.", icon="🤖")
    else:
        c1, c2, c3 = st.columns(3)
        target = c1.selectbox("Series", ["Total", "Domestic", "International"])
        horizon = c2.slider("Months ahead", 3, 24, config.FORECAST_HORIZON)
        series = m[target]
        scores, test_preds = _scores(ui.data_version(), target, series)
        best = scores.dropna(subset=["MAPE %"]).iloc[0]["Model"]
        model = c3.selectbox("Model", list(forecasting.MODELS), index=list(forecasting.MODELS).index(best))
        fc = forecasting.forecast(series, model=model, horizon=horizon).forecast
        hist = series.loc[str(series.index[-1].year - 3):]
        fig = go.Figure()
        fig.add_scatter(x=list(fc.index) + list(fc.index[::-1]), y=list(fc["upper"]) + list(fc["lower"][::-1]),
                        fill="toself", fillcolor="rgba(235,104,52,0.15)", line=dict(width=0), name="80% interval",
                        hoverinfo="skip")
        fig.add_scatter(x=hist.index, y=hist, name="Actual", line=dict(color=ui.C_DOM, width=2))
        fig.add_scatter(x=[hist.index[-1]] + list(fc.index), y=[hist.iloc[-1]] + list(fc["forecast"]),
                        name=f"Forecast ({model})", line=dict(color=ui.C_INTL, width=2, dash="dash"))
        ui.show(ui.style(fig, 420))
        mape = scores.set_index("Model").loc[model, "MAPE %"]
        st.markdown(f"<div class='note'>Shaded band = 80% prediction interval. Months ahead and the model can be "
                    f"changed above; the default is the model with the lowest test error.</div>", unsafe_allow_html=True)

        ui.section("Model accuracy", "How well did the models predict the last 12 months?",
                   f"Each model was trained on data up to {test_preds.index[0] - pd.offsets.MonthBegin(1):%b %Y} "
                   f"and asked to predict the following {len(test_preds)} months it had not seen.")
        c1, c2 = st.columns([3, 2])
        with c1:
            fig = go.Figure()
            fig.add_scatter(x=test_preds.index, y=test_preds["Actual"], name="Actual", mode="lines+markers",
                            line=dict(color=ui.C_DOM, width=3), marker=dict(size=8))
            fig.add_scatter(x=test_preds.index, y=test_preds[model], name=model, mode="lines+markers",
                            line=dict(color=ui.C_INTL, width=2, dash="dash"), marker=dict(size=7))
            fig.update_traces(hovertemplate="%{y:,.0f}")
            fig.update_xaxes(tickformat="%b\n%Y")
            ui.show(ui.style(fig, 360))
        with c2:
            ui.kpi(st, f"Average error ({model})", f"{mape:.1f}%", None,
                   f"MAPE on {len(test_preds)} unseen months · lower is better", "🎯")
            st.write("")
            tbl = scores[["Model", "MAPE %", "MAE", "RMSE"]].copy()
            st.dataframe(tbl, hide_index=True, width="stretch",
                         column_config={"MAPE %": st.column_config.NumberColumn("MAPE", format="%.1f%%"),
                                        "MAE": st.column_config.NumberColumn("MAE (visitors)", format="%,.0f"),
                                        "RMSE": st.column_config.NumberColumn("RMSE (visitors)", format="%,.0f")})
        ui.insight("Most of the error comes from holidays that move between months each year (Hari Raya, Chinese New "
                   "Year, school holidays). A month can swing by tens of thousands of visitors from one year to the "
                   "next for that reason alone.", "🎯")
    st.page_link("views/hotels.py", label="Estimate hotel demand with the Demand planner", icon="🏨")
    ui.footer(d)


render()
