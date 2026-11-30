"""Trends: monthly patterns, market seasonality, yearly growth, domestic tourism."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
from src import analytics, hotels, ui

LINE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]


def render():
    d = ui.data()
    monthly, yearly, ind, dom = d["monthly"], d["yearly"], d["ind"], d["domestic"]
    text, chips = "Every month brings a different crowd to Sabah.", []
    if not monthly.empty:
        mt = analytics.monthly_totals(monthly)
        pk = mt["Total"].idxmax()
        yr0 = int(monthly["year"].max())
        cur0 = monthly[(monthly["year"] == yr0) & (monthly["visitor_type"] == "International")]
        tm = cur0.groupby("country")["arrivals"].sum()
        tm = tm[~tm.index.str.startswith("Other")].nlargest(3).index
        pm = [f"{c} in {analytics.MONTH_NAMES[cur0[cur0['country'] == c].groupby('month')['arrivals'].sum().idxmax() - 1]}"
              for c in tm]
        text = f"{pk:%B} was the busiest month of {yr0} so far, with {ui.fmt(mt.loc[pk, 'Total'])} arrivals."
        if len(pm) > 1:
            text += " Each market has its own season: " + ", ".join(pm[:-1]) + f" and {pm[-1]}."
        chips = [f"<b>{pk:%b}</b> busiest month of {yr0}", f"<b>{ui.fmt(mt.loc[pk, 'Total'])}</b> arrivals that month"]
    dv = hotels.indicator(ind, "Domestic visitors") if not ind.empty else pd.Series(dtype=float)
    if len(dv):
        chips.append(f"<b>{ui.fmt(dv.iloc[-1], 1)}</b> domestic visitors · {int(dv.index[-1])}")
    ui.hero("Seasons", "A destination for every season", text, chips)
    if monthly.empty:
        st.info("Monthly data has not been loaded yet.")
    else:
        m = analytics.monthly_totals(monthly)
        ui.section("Monthly", "Arrivals month by month", "Hover to compare Malaysian and international visitors.")
        c1, c2 = st.columns([3, 1])
        series = c2.radio("Show", ["Malaysian & international", "Total", "Month-on-month change"], key="tr_series")
        fig = go.Figure()
        if series == "Total":
            fig.add_scatter(x=m.index, y=m["Total"], name="Total", mode="lines+markers",
                            line=dict(color=ui.C_DOM, width=3), marker=dict(size=8), fill="tozeroy",
                            fillcolor="rgba(42,120,214,0.10)")
        elif series == "Month-on-month change":
            ch = m["Total"].pct_change() * 100
            fig.add_bar(x=m.index, y=ch, marker_color=np.where(ch >= 0, ui.C_DOM, ui.C_INTL), name="Change")
            fig.update_yaxes(ticksuffix="%")
        else:
            for vt, name in (("Domestic", "Malaysian"), ("International", "International")):
                fig.add_scatter(x=m.index, y=m[vt], name=name, mode="lines+markers",
                                line=dict(color=ui.VT_COLORS[vt], width=3), marker=dict(size=8))
        fig.update_traces(hovertemplate="%{y:,.0f}" if series != "Month-on-month change" else "%{y:+.1f}%")
        fig.update_xaxes(dtick="M1", tickformat="%b\n%Y")
        if m.index.min() <= pd.Timestamp(config.COVID_END):
            fig.add_vrect(x0=config.COVID_START, x1=config.COVID_END, fillcolor="gray", opacity=0.08, line_width=0)
        with c1:
            ui.show(ui.style(fig, 380, legend=series != "Month-on-month change"))
        peak = m["Total"].idxmax()
        ui.insight(f"Busiest month so far: <b>{peak:%B %Y}</b> with {ui.fmt(m.loc[peak, 'Total'])} arrivals "
                   f"({ui.fmt(m.loc[peak, 'Domestic'])} Malaysian, {ui.fmt(m.loc[peak, 'International'])} international).",
                   "📅")

        # ---- market seasonality --------------------------------------------------
        ui.section("Seasonality by market", "Each market has its own peak season",
                   "Choose markets to compare. The heatmap shows what share of each market's visitors came in each month.")
        intl = monthly[monthly["visitor_type"] == "International"]
        yr = int(monthly["year"].max())
        cur = intl[intl["year"] == yr]
        tops = cur.groupby("country")["arrivals"].sum()
        tops = tops[~tops.index.str.startswith("Other")].sort_values(ascending=False)
        pick = st.multiselect("Markets", tops.index.tolist(), default=tops.index[:5].tolist(), max_selections=8,
                              key="tr_markets")
        if pick:
            c1, c2 = st.columns(2)
            with c1:
                fig = go.Figure()
                for i, c in enumerate(pick):
                    s = cur[cur["country"] == c].groupby("period")["arrivals"].sum()
                    fig.add_scatter(x=s.index, y=s, name=c, mode="lines+markers",
                                    line=dict(color=LINE_COLORS[i % 8], width=2.5), marker=dict(size=7),
                                    hovertemplate=c + ": %{y:,.0f}<extra></extra>")
                logy = st.toggle("Log scale", value=len(pick) > 2, key="tr_log")
                if logy:
                    v = cur[cur["country"].isin(pick)]["arrivals"]
                    ui.log_axis(fig, max(v[v > 0].min(), 1), v.max(), axis="y")
                fig.update_xaxes(tickformat="%b")
                fig.update_layout(title=f"Monthly visitors by market, {yr}")
                ui.show(ui.style(fig, 400, hover="x unified"))
            with c2:
                h = cur[cur["country"].isin(pick)].pivot_table(index="country", columns="month", values="arrivals",
                                                               aggfunc="sum").reindex(pick)
                share = h.div(h.sum(axis=1), axis=0) * 100
                share.columns = [analytics.MONTH_NAMES[c - 1] for c in share.columns]
                fig = px.imshow(share, color_continuous_scale=ui.SEQ, aspect="auto", text_auto=".0f",
                                labels=dict(color="% of year"))
                fig.update_traces(hovertemplate="%{y}, %{x}: %{z:.1f}% of the market's visitors<extra></extra>")
                fig.update_layout(title=f"Share of each market's {yr} visitors by month (%)")
                ui.show(ui.style(fig, 400, legend=False, hover="closest"))
            peaks = share.idxmax(axis=1)
            ui.insight("Peak month by market: " + ", ".join(f"<b>{c}</b> {p}" for c, p in peaks.items()) + ".", "🗓️")

        if len(m) >= 25:
            ui.section("Seasonal pattern", "Average month (100 = typical month)")
            si = analytics.seasonal_index(monthly)
            if not si.empty:
                fig = go.Figure(go.Bar(x=si["month_name"], y=si["index"],
                                       marker_color=np.where(si["index"] >= 100, ui.C_DOM, ui.C_MUTED)))
                fig.add_hline(y=100, line_dash="dot", line_color="gray")
                ui.show(ui.style(fig, 320, legend=False))

    # ---- yearly growth -------------------------------------------------------
    ui.section("Year on year", "Annual growth in arrivals", "Full years only.")
    y = yearly[yearly["Months"] == 12].copy()
    if len(y) >= 2:
        y["Malaysian YoY %"] = y["Domestic"].pct_change() * 100
        y["International YoY %"] = y["International"].pct_change() * 100
        which = st.segmented_control("Series", ["Total", "Malaysian", "International"], default="Total",
                                     key="tr_yoy") or "Total"
        col = {"Total": "Total YoY %", "Malaysian": "Malaysian YoY %", "International": "International YoY %"}[which]
        gy = y[col].dropna()
        fig = go.Figure(go.Bar(x=gy.index.astype(str), y=gy, marker_color=np.where(gy >= 0, ui.C_DOM, ui.C_INTL),
                               text=gy.map("{:+.0f}%".format), textposition="outside",
                               hovertemplate="%{x}: %{y:+.1f}%<extra></extra>"))
        fig.update_yaxes(ticksuffix="%")
        ui.show(ui.style(fig, 340, legend=False))
        st.markdown("<div class='note'>Blue = growth, orange = decline. 2022-2023 growth rates are very large "
                    "because they are measured from pandemic lows.</div>", unsafe_allow_html=True)

    # ---- domestic tourism (DOSM) -----------------------------------------------
    if not ind.empty:
        ui.section("Domestic tourism", "Malaysians travelling in Sabah (DOSM survey)",
                   "Includes Sabah residents travelling within the state, so totals are larger than STB arrivals.")
        opts = {"Domestic visitors": "Visitors", "Domestic tourism trips": "Trips",
                "Domestic tourism receipts": "Receipts (RM million)", "Average receipts per visitor": "Spend per visitor (RM)"}
        sel = st.segmented_control("Measure", list(opts.values()), default="Visitors", key="tr_dom") or "Visitors"
        name = {v: k for k, v in opts.items()}[sel]
        c1, c2 = st.columns([3, 2])
        with c1:
            s = hotels.indicator(ind, name)
            fig = go.Figure(go.Bar(x=s.index.astype(str), y=s, marker_color=ui.C_DOM,
                                   text=[ui.fmt(v) if v > 10000 else f"{v:,.0f}" for v in s], textposition="outside",
                                   hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
            fig.update_layout(title=sel)
            ui.show(ui.style(fig, 340, legend=False))
        with c2:
            ex = hotels.indicator(ind, "Domestic excursionists (same-day)")
            to = hotels.indicator(ind, "Domestic tourists (overnight)")
            if len(ex) and len(to):
                fig = go.Figure()
                fig.add_bar(x=ex.index.astype(str), y=ex, name="Same-day visitors", marker_color=ui.C_MUTED)
                fig.add_bar(x=to.index.astype(str), y=to, name="Overnight tourists", marker_color=ui.C_THIRD)
                fig.update_traces(hovertemplate="%{y:,.0f}", marker_line=dict(width=1, color="white"))
                fig.update_layout(barmode="stack", title="Same-day vs overnight")
                ui.show(ui.style(fig, 340))
    ui.footer(d)


render()
