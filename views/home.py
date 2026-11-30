"""Home: Sabah tourism at a glance."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import analytics, forecasting, hotels, ui


def render():
    d = ui.data()
    yearly, monthly, annual = d["yearly"], d["monthly"], d["annual"]
    if yearly.empty:
        st.warning("No data has been loaded yet. Please check back soon.")
        return
    latest = int(yearly.index.max())
    hl = analytics.headline(monthly, annual, latest)
    g = hotels.guests_table(d["guests"]) if not d["guests"].empty else pd.DataFrame()
    n_hotels = hotels.supply_totals(d["supply"])["hotels"].iloc[-1] if not d["supply"].empty else None

    full_y = yearly[yearly["Months"] == 12]
    ly = int(full_y.index.max()) if len(full_y) else None
    lead = (f"{ui.fmt(full_y.loc[ly, 'Total'])} visitors discovered Sabah in {ly}, and "
            f"{ui.fmt(hl['total'])} more have arrived in {hl['period']}") if ly else f"{ui.fmt(hl['total'])} visitors in {hl['period']}"
    if hl["total_growth"] is not None:
        lead += f", {abs(hl['total_growth']):.1f}% {'ahead of' if hl['total_growth'] >= 0 else 'behind'} the same months last year"
    ui.hero("Malaysian Borneo · Land Below the Wind",
            "From Kinabalu's summit to Semporna's reefs",
            lead + ".",
            [f"<b>{ui.fmt(hl['total'])}</b> visitors · {hl['period']}",
             f"<b>{hl['markets']}</b> source markets",
             f"<b>{hl['top_market']}</b> top market",
             f"<b>{int(n_hotels):,}</b> hotels" if n_hotels else ""])

    # ---- KPI cards with year switch ------------------------------------------------
    years = [int(y) for y in yearly.index]
    c1, c2 = st.columns([3, 2])
    with c1:
        ui.section("At a glance", "Visitor arrivals",
                   "Growth compares the same months of the previous year.")
    with c2:
        st.write("")
        year = st.segmented_control("Year", years[::-1][:6], default=latest, key="home_year",
                                    label_visibility="collapsed") or latest
    k = analytics.headline(monthly, annual, year)
    cols = st.columns(4)
    ui.kpi(cols[0], "Total arrivals", ui.fmt(k["total"]), k["total_growth"], k["period"], "🧳", "YoY")
    ui.kpi(cols[1], "Malaysian visitors", ui.fmt(k["domestic"]), k["domestic_growth"], "from outside Sabah", "🇲🇾", "YoY")
    ui.kpi(cols[2], "International visitors", ui.fmt(k["international"]), k["international_growth"],
           f"{k['international_share']:.1f}% of all arrivals", "✈️", "YoY")
    ui.kpi(cols[3], "Top source market", k["top_market"], None,
           f"{ui.fmt(k['top_market_arrivals'])} visitors · {k['top_market_share']:.0f}% of international", "🏆")

    # ---- Yearly story ------------------------------------------------------------
    ui.section("The recovery story", "From pandemic lows to record arrivals",
               "Click a legend item to hide a series; hover for exact numbers.")
    view = st.segmented_control("View", ["Arrivals", "Share of arrivals"], default="Arrivals", key="home_view",
                                label_visibility="collapsed") or "Arrivals"
    y = yearly.copy()
    y["label"] = [str(i) if m == 12 else f"{i}*" for i, m in zip(y.index, y["Months"])]
    proj = forecasting.annual_projection(monthly, annual, latest) if yearly.loc[latest, "Months"] < 12 else None
    fig = go.Figure()
    for vt in ("Domestic", "International"):
        vals = y[vt] if view == "Arrivals" else y[vt] / y["Total"] * 100
        fig.add_bar(x=y["label"], y=vals, name="Malaysian" if vt == "Domestic" else vt,
                    marker=dict(color=ui.VT_COLORS[vt], line=dict(width=1, color="white")),
                    hovertemplate="%{y:,.0f}" if view == "Arrivals" else "%{y:.1f}%")
    if proj and view == "Arrivals":
        for vt in ("Domestic", "International"):
            fig.add_bar(x=[f"{latest} (projected)"], y=[proj[vt]["projected"]],
                        name=f"{'Malaysian' if vt == 'Domestic' else vt} (projected)", showlegend=False,
                        marker=dict(color=ui.VT_COLORS[vt], opacity=0.35, pattern_shape="/",
                                    line=dict(width=1, color=ui.VT_COLORS[vt])),
                        hovertemplate="%{y:,.0f} (projected)")
    fig.update_layout(barmode="stack", bargap=0.3)
    if view != "Arrivals":
        fig.update_yaxes(ticksuffix="%", range=[0, 100])
    ui.show(ui.style(fig, 400))
    st.markdown(f'<div class="note">* {latest} is year-to-date ({hl["period"]}). '
                f'{"The hatched bar is a full-year projection: year-to-date × last year’s full-year / same-period ratio." if proj else ""}</div>',
                unsafe_allow_html=True)

    # ---- Map -----------------------------------------------------------------------
    ui.section("Source markets", "Where Sabah's international visitors come from",
               "Line thickness shows the number of visitors travelling to Sabah. Drag the slider to change the year.")
    mk = d["markets"]
    labels = list(dict.fromkeys(mk.sort_values("year")["label"]))
    sel = st.select_slider("Year", labels, value=labels[-1], key="map_year", label_visibility="collapsed")
    m = mk[mk["label"] == sel].groupby("country", as_index=False)["arrivals"].sum()
    m = m[m["country"].isin(ui.GEO) & (m["arrivals"] > 0)].copy()
    m["iso"] = m["country"].map(lambda c: ui.GEO[c][0])
    m["lat"] = m["country"].map(lambda c: ui.GEO[c][1])
    m["lon"] = m["country"].map(lambda c: ui.GEO[c][2])
    m = m.sort_values("arrivals", ascending=False)
    fig = go.Figure(go.Choropleth(locations=m["iso"], z=np.log10(m["arrivals"]), text=m["country"],
                                  customdata=m["arrivals"], colorscale=ui.SEQ, showscale=False,
                                  marker_line_color="white", marker_line_width=0.5,
                                  hovertemplate="<b>%{text}</b><br>%{customdata:,.0f} visitors<extra></extra>"))
    top = m.head(10)
    mx = top["arrivals"].max() if len(top) else 1
    for r in top.itertuples():
        fig.add_trace(go.Scattergeo(lon=[r.lon, ui.SABAH[1]], lat=[r.lat, ui.SABAH[0]], mode="lines",
                                    line=dict(width=1 + 9 * r.arrivals / mx, color=ui.C_INTL), opacity=0.55,
                                    hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scattergeo(lon=[ui.SABAH[1]], lat=[ui.SABAH[0]], mode="markers+text", text=["Sabah"],
                                textposition="bottom center", marker=dict(size=13, color=ui.C_THIRD,
                                                                          line=dict(width=2, color="white")),
                                textfont=dict(size=13, color=ui.C_INK), hoverinfo="skip", showlegend=False))
    fig.update_geos(projection_type="natural earth", showcountries=True, countrycolor="rgba(128,128,128,0.25)",
                    showcoastlines=False, showland=True, landcolor="#f1f1ee", showocean=True, oceancolor="#eef5f8",
                    showframe=False, lataxis_range=[-50, 72], lonaxis_range=[-130, 180])
    c1, c2 = st.columns([3, 1])
    with c1:
        ui.show(ui.style(fig, 470, legend=False, hover="closest"))
    with c2:
        st.markdown(f"**Top markets · {sel}**")
        tot = mk[mk["label"] == sel]["arrivals"].sum()
        for i, r in enumerate(m.head(8).itertuples(), start=1):
            st.markdown(f"{i}. **{r.country}** — {ui.fmt(r.arrivals)} "
                        f"<span class='note'>({r.arrivals / tot * 100:.1f}%)</span>", unsafe_allow_html=True)
        grouped = tot - m["arrivals"].sum()
        if grouped > 0:
            st.markdown(f"<div class='note'>{ui.fmt(grouped)} visitors are reported only as regional groups "
                        f"(e.g. 'Others Europe') and are not on the map.</div>", unsafe_allow_html=True)

    # ---- Highlights ---------------------------------------------------------------
    ui.section("Highlights", "What the data says")
    a, b = st.columns(2)
    with a:
        if hl["total_growth"] is not None:
            ui.insight(f"<b>{hl['period']}</b>: {ui.fmt(hl['total'])} arrivals, "
                       f"<b>{hl['total_growth']:+.1f}%</b> on the same period last year.", "📈")
        if proj:
            ui.insight(f"If the rest of {latest} follows last year's seasonal pattern, Sabah is on track for about "
                       f"<b>{ui.fmt(proj['Total']['projected'])}</b> arrivals "
                       f"({proj['Total']['growth %']:+.1f}% vs {latest - 1}).", "🔮")
        if hl["fastest"]:
            ui.insight(f"Fastest-growing major market: <b>{hl['fastest'][0]}</b> "
                       f"({hl['fastest'][1]:+.1f}% vs same period last year).", "🚀")
    with b:
        ui.insight(f"<b>{hl['top_market']}</b> alone brings {hl['top_market_share']:.0f}% of international visitors "
                   f"in {hl['period']}.", "🏆")
        if not g.empty:
            gy = int(g.index.max())
            ui.insight(f"Hotels hosted <b>{ui.fmt(g.loc[gy, 'Total'])}</b> guests in {gy} "
                       f"({g.loc[gy, 'Total YoY %']:+.1f}%); "
                       f"{g.loc[gy, 'International share %']:.0f}% were international.", "🏨")
        if d["search_top"] is not None:
            ui.insight(f"Most-searched on Google: <b>{d['search_top'].title()}</b>. "
                       f"Malaysians look for mountain getaways, islands and homestays.", "🔍")
        full = yearly[yearly["Months"] == 12]
        if len(full) >= 2:
            lo = full["Total"].idxmin()
            ui.insight(f"Arrivals grew from {ui.fmt(full.loc[lo, 'Total'])} in {lo} to "
                       f"{ui.fmt(full['Total'].iloc[-1])} in {full.index[-1]} "
                       f"(×{full['Total'].iloc[-1] / full.loc[lo, 'Total']:.1f}).", "🌱")

    st.write("")
    c = st.columns(5)
    c[0].page_link("views/visitors.py", label="Explore visitor markets", icon="🌏")
    c[1].page_link("views/trends.py", label="See monthly trends", icon="📈")
    c[2].page_link("views/hotels.py", label="Hotels & accommodation", icon="🏨")
    c[3].page_link("views/search.py", label="What people search", icon="🔍")
    c[4].page_link("views/outlook.py", label="Tourism outlook", icon="🔮")
    ui.footer(d)


render()
