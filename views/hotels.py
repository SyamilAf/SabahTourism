"""Hotels & accommodation: demand (guests), supply (hotels, rooms), stay & spend, scenario planner."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import forecasting, hotels, ui

GROUP_COLORS = {"Star-rated": ui.C_DOM, "Orchid (budget)": ui.C_INTL, "Unrated": ui.C_MUTED}


def render():
    d = ui.data()
    guests, supply, ind = d["guests"], d["supply"], d["ind"]
    if guests.empty or supply.empty:
        st.warning("Hotel statistics have not been loaded yet. Please check back soon.")
        return
    g = hotels.guests_table(guests)
    s = hotels.supply_totals(supply)
    ds = hotels.demand_supply(guests, supply)
    gy, sy = int(g.index.max()), int(s.index.max())
    alos = hotels.indicator(ind, "Average length of stay")

    ui.hero("Hotels & stays", "Where Sabah's visitors stay",
            f"From beachfront resorts in Kota Kinabalu to homestays in the cool hills of Kundasang, Sabah's "
            f"{int(s.loc[sy, 'hotels']):,} hotels welcomed {ui.fmt(g.loc[gy, 'Total'])} guests in {gy}, "
            f"{g.loc[gy, 'Total YoY %']:+.1f}% on the year before.",
            [f"<b>{int(s.loc[sy, 'hotels']):,}</b> hotels", f"<b>{int(s.loc[sy, 'rooms']):,}</b> rooms",
             f"<b>{ui.fmt(g.loc[gy, 'Total'])}</b> hotel guests · {gy}",
             f"<b>{alos.iloc[-1]:.2f}</b> nights average stay" if len(alos) else ""])

    years = [int(y) for y in g.index]
    c1, c2 = st.columns([3, 2])
    with c1:
        ui.section("Key figures", f"Hotel performance")
    with c2:
        st.write("")
        year = st.segmented_control("Year", years[::-1], default=gy, key="hotel_year",
                                    label_visibility="collapsed") or gy
    prev = year - 1 if year - 1 in g.index else None

    def gr(df, col):
        return (df.loc[year, col] / df.loc[prev, col] - 1) * 100 if prev and prev in df.index else None

    cols = st.columns(5)
    ui.kpi(cols[0], "Hotel guests", ui.fmt(g.loc[year, "Total"]), gr(g, "Total"), "check-ins, domestic + international", "👥", "YoY")
    ui.kpi(cols[1], "International guests", ui.fmt(g.loc[year, "International"]), gr(g, "International"),
           f"{g.loc[year, 'International share %']:.1f}% of guests", "✈️", "YoY")
    ui.kpi(cols[2], "Rooms available", f"{int(s.loc[year, 'rooms']):,}" if year in s.index else "-",
           gr(s, "rooms") if year in s.index else None, f"{int(s.loc[year, 'hotels']):,} hotels" if year in s.index else "",
           "🛏️", "YoY")
    ui.kpi(cols[3], "Guests per room", f"{ds.loc[year, 'Guests per room']:.0f}" if year in ds.index else "-",
           gr(ds, "Guests per room") if year in ds.index else None, "guests per room per year", "📊", "YoY")
    ui.kpi(cols[4], "Average stay", f"{alos.get(year, np.nan):.2f} nights" if year in alos.index else "-",
           (alos.get(year) / alos.get(prev) - 1) * 100 if prev in alos.index and year in alos.index else None,
           "domestic tourists", "🌙", "YoY")

    tabs = st.tabs(["👥 Guest demand", "🏨 Room supply", "⚖️ Demand vs supply", "💳 Stay & spending",
                    "🔮 Demand planner"])

    # ---------------------------------------------------------------- demand
    with tabs[0]:
        c1, c2 = st.columns([3, 2])
        with c1:
            mode = st.segmented_control("Show", ["Guests", "Share %"], default="Guests", key="g_mode") or "Guests"
            fig = go.Figure()
            for vt in ("Domestic", "International"):
                vals = g[vt] if mode == "Guests" else g[vt] / g["Total"] * 100
                fig.add_bar(x=g.index.astype(str), y=vals, name=vt, marker_color=ui.VT_COLORS[vt],
                            marker_line=dict(width=1, color="white"),
                            hovertemplate="%{y:,.0f}" if mode == "Guests" else "%{y:.1f}%")
            fig.update_layout(barmode="stack", bargap=0.35, title="Hotel guests in Sabah")
            if mode != "Guests":
                fig.update_yaxes(ticksuffix="%", range=[0, 100])
            ui.show(ui.style(fig, 380))
        with c2:
            mal = hotels.guests_table(guests, "Malaysia")
            if not mal.empty:
                share = (g["Total"] / mal["Total"] * 100).dropna()
                share_i = (g["International"] / mal["International"] * 100).dropna()
                fig = go.Figure()
                fig.add_scatter(x=share.index.astype(str), y=share, name="All guests", mode="lines+markers",
                                line=dict(color=ui.C_DOM, width=2), marker=dict(size=9))
                fig.add_scatter(x=share_i.index.astype(str), y=share_i, name="International guests",
                                mode="lines+markers", line=dict(color=ui.C_INTL, width=2), marker=dict(size=9))
                fig.update_yaxes(ticksuffix="%", rangemode="tozero")
                fig.update_traces(hovertemplate="%{y:.1f}%")
                fig.update_layout(title="Sabah's share of Malaysia's hotel guests")
                ui.show(ui.style(fig, 380))
        ui.insight(f"International guests rose from {g.loc[years[0], 'International share %']:.0f}% of hotel guests in "
                   f"{years[0]} to <b>{g.loc[gy, 'International share %']:.0f}%</b> in {gy}, while domestic guests "
                   f"{'fell' if g.loc[gy, 'Domestic'] < g.loc[gy - 1, 'Domestic'] else 'grew'} "
                   f"{abs(g.loc[gy, 'Domestic'] / g.loc[gy - 1, 'Domestic'] - 1) * 100:.1f}% in {gy}.", "✈️")

    # ---------------------------------------------------------------- supply
    with tabs[1]:
        f1, f2, f3 = st.columns([2, 2, 3])
        dim = f1.radio("Group by", ["Star rating", "Location"], horizontal=True, key="sup_dim")
        metric = f2.radio("Measure", ["Rooms", "Hotels"], horizontal=True, key="sup_metric")
        syears = sorted(supply["year"].unique())
        syear = f3.select_slider("Year", syears, value=syears[-1], key="sup_year")
        dimension = "star_rating" if dim == "Star rating" else "location"
        sb = hotels.supply_by(supply, dimension, syear)
        col = metric.lower()
        c1, c2 = st.columns([3, 2])
        with c1:
            if dimension == "star_rating":
                fig = px.bar(sb, x=col, y="category", color="group", orientation="h",
                             color_discrete_map=GROUP_COLORS, custom_data=["hotels", "rooms", "rooms per hotel"],
                             category_orders={"category": hotels.STAR_ORDER[::-1]},
                             labels={col: metric, "category": "", "group": ""})
            else:
                fig = px.bar(sb.sort_values(col), x=col, y="category", orientation="h",
                             color_discrete_sequence=[ui.C_DOM], custom_data=["hotels", "rooms", "rooms per hotel"],
                             labels={col: metric, "category": ""})
            fig.update_traces(hovertemplate="<b>%{y}</b><br>%{customdata[0]:,} hotels · %{customdata[1]:,} rooms"
                                            "<br>%{customdata[2]:.0f} rooms per hotel<extra></extra>",
                              marker_line=dict(width=1, color="white"))
            fig.update_layout(title=f"{metric} by {dim.lower()}, {syear}")
            ui.show(ui.style(fig, 400, hover="closest"))
        with c2:
            fig = px.treemap(sb, path=["group", "category"] if dimension == "star_rating" else ["category"],
                             values=col, color="group" if dimension == "star_rating" else None,
                             color_discrete_map=GROUP_COLORS if dimension == "star_rating" else None,
                             color_discrete_sequence=[ui.C_DOM])
            fig.update_traces(texttemplate="<b>%{label}</b><br>%{value:,}<br>%{percentRoot:.0%}",
                              hovertemplate="<b>%{label}</b><br>%{value:,} " + col + "<extra></extra>",
                              marker=dict(line=dict(width=2, color="white")))
            fig.update_layout(title="Click a block to zoom in")
            ui.show(ui.style(fig, 400, legend=False, hover="closest"))
        sg = supply[supply["dimension"] == dimension].groupby(["year", "category"], as_index=False)["rooms"].sum()
        first, last = sg[sg["year"] == syears[0]].set_index("category")["rooms"], \
            sg[sg["year"] == syears[-1]].set_index("category")["rooms"]
        ch = (last - first).sort_values(ascending=False)
        ui.insight(f"Between {syears[0]} and {syears[-1]} Sabah added <b>{int(ch.sum()):,} rooms</b>; the biggest "
                   f"increase was in <b>{ch.index[0]}</b> (+{int(ch.iloc[0]):,}). "
                   f"{sb.sort_values('rooms', ascending=False).iloc[0]['category']} holds the most rooms in {syear}.", "🏗️")

    # ---------------------------------------------------------------- demand vs supply
    with tabs[2]:
        c1, c2 = st.columns([3, 2])
        with c1:
            base = st.segmented_control("Index base year (=100)", list(ds.index), default=int(ds.index[2])
                                        if len(ds) > 2 else int(ds.index[0]), key="ds_base") or int(ds.index[0])
            ix = hotels.indexed(ds, ["Total", "rooms"], base)
            fig = go.Figure()
            fig.add_scatter(x=ix.index.astype(str), y=ix["Total"], name="Hotel guests (demand)",
                            mode="lines+markers", line=dict(color=ui.C_INTL, width=3), marker=dict(size=9))
            fig.add_scatter(x=ix.index.astype(str), y=ix["rooms"], name="Rooms available (supply)",
                            mode="lines+markers", line=dict(color=ui.C_DOM, width=3), marker=dict(size=9))
            fig.add_hline(y=100, line_dash="dot", line_color="gray")
            fig.update_traces(hovertemplate="%{y:.0f}")
            fig.update_layout(title=f"Demand vs supply, indexed ({base} = 100)")
            ui.show(ui.style(fig, 380))
        with c2:
            fig = go.Figure(go.Bar(x=ds.index.astype(str), y=ds["Guests per room"], cliponaxis=False,
                                   marker_color=[ui.C_THIRD if y == year else ui.C_MUTED for y in ds.index],
                                   text=ds["Guests per room"].round(0), textposition="outside",
                                   hovertemplate="%{x}: %{y:.0f} guests per room<extra></extra>"))
            fig.update_layout(title="Guests per room per year")
            ui.show(ui.style(fig, 380, legend=False))
        gg = (ds["Total"].iloc[-1] / ds["Total"].iloc[-2] - 1) * 100
        rg = (ds["rooms"].iloc[-1] / ds["rooms"].iloc[-2] - 1) * 100
        ui.insight(f"In {ds.index[-1]} hotel guests grew <b>{gg:+.1f}%</b> while room supply grew only "
                   f"<b>{rg:+.1f}%</b>, so each room served {ds['Guests per room'].iloc[-1]:.0f} guests "
                   f"(vs {ds['Guests per room'].iloc[-2]:.0f} a year earlier). "
                   f"{'Demand is outpacing supply, so new rooms will be needed if growth continues.' if gg > rg else 'Supply is keeping pace with demand.'}",
                   "⚖️")
        st.markdown('<div class="note">Indexing puts guests and rooms on one scale: each line shows growth '
                    'relative to the base year. Guests per room = hotel guests ÷ rooms available.</div>',
                    unsafe_allow_html=True)

    # ---------------------------------------------------------------- stay & spending
    with tabs[3]:
        c1, c2 = st.columns(2)
        with c1:
            nights = hotels.indicator(ind, "Nights stayed")
            fig = go.Figure()
            fig.add_bar(x=nights.index.astype(str), y=nights, name="Nights stayed", marker_color=ui.C_DOM,
                        hovertemplate="%{y:,.0f} nights<extra></extra>")
            fig.update_layout(title="Nights stayed by domestic tourists")
            ui.show(ui.style(fig, 340, legend=False))
            fig = go.Figure(go.Scatter(x=alos.index.astype(str), y=alos, mode="lines+markers+text",
                                       text=alos.round(2), textposition="top center",
                                       line=dict(color=ui.C_THIRD, width=3), marker=dict(size=10),
                                       hovertemplate="%{y:.2f} nights<extra></extra>"))
            fig.update_yaxes(range=[0, alos.max() * 1.25])
            fig.update_layout(title="Average length of stay (nights)")
            ui.show(ui.style(fig, 300, legend=False))
        with c2:
            sp_years = sorted(ind[ind["indicator"].str.startswith("Domestic spend:")]["year"].unique())
            spy = st.select_slider("Spending year", sp_years, value=sp_years[-1], key="sp_year")
            mix = hotels.spending_mix(ind, spy)
            fig = go.Figure(go.Bar(x=mix["value"], y=mix["component"], orientation="h",
                                   marker_color=[ui.C_INTL if c == "Accommodation" else ui.C_DOM for c in mix["component"]],
                                   text=mix["share %"].map("{:.0f}%".format), textposition="outside",
                                   hovertemplate="%{y}: RM %{x:,.0f} million<extra></extra>"))
            fig.update_yaxes(categoryorder="total ascending")
            fig.update_xaxes(range=[0, mix["value"].max() * 1.15])
            fig.update_layout(title=f"What domestic visitors spend on, {spy} (RM million)")
            ui.show(ui.style(fig, 340, legend=False, hover="closest"))
            acc = hotels.accommodation_spend(ind)
            if not acc.empty:
                fig = go.Figure()
                for who, color in (("Inbound", ui.C_INTL), ("Domestic", ui.C_DOM)):
                    if (who, "RM million") in acc:
                        fig.add_bar(x=acc.index.astype(str), y=acc[(who, "RM million")], name=f"{who} visitors",
                                    marker_color=color, customdata=acc[(who, "share %")],
                                    hovertemplate="RM %{y:,.0f}M (%{customdata:.0f}% of their spending)")
                fig.update_layout(barmode="group", title="Spending on accommodation & food services (RM million)")
                ui.show(ui.style(fig, 300))
        acc_share = mix.loc[mix["component"] == "Accommodation", "share %"]
        if len(acc_share):
            ui.insight(f"Accommodation is <b>{acc_share.iloc[0]:.0f}%</b> of what domestic visitors spend in {spy}. "
                       f"Tourists stayed {alos.iloc[-1]:.2f} nights on average in {alos.index[-1]}, "
                       f"up from {alos.iloc[0]:.2f} in {alos.index[0]}.", "💳")

    # ---------------------------------------------------------------- planner
    with tabs[4]:
        ratios = hotels.guests_per_arrival(guests, d["yearly"])
        if ratios.empty:
            st.info("Needs visitor arrivals and hotel guests for at least one common year.")
        else:
            base_year = int(ratios.index.max())
            yearly = d["yearly"]
            latest = int(yearly.index.max())
            proj = forecasting.annual_projection(d["monthly"], d["annual"], latest)
            st.markdown(f"Estimate hotel demand for the years after {base_year} (the last year with published "
                        f"hotel figures). Each visitor arrival generated **{ratios.loc[base_year, 'Domestic ratio']:.2f}** "
                        f"(Malaysian) and **{ratios.loc[base_year, 'International ratio']:.2f}** (international) hotel "
                        f"check-ins in {base_year}. Adjust the assumptions to see the effect.")
            c1, c2, c3 = st.columns(3)
            def_dom = proj["Domestic"]["growth %"] if proj else 3.0
            def_int = proj["International"]["growth %"] if proj else 5.0
            gd = c1.slider(f"Malaysian arrivals growth {latest} (%)", -30.0, 40.0, float(round(def_dom, 1)), 0.5)
            gi = c2.slider(f"International arrivals growth {latest} (%)", -30.0, 60.0, float(round(def_int, 1)), 0.5)
            rooms_g = c3.slider(f"Room supply growth per year after {sy} (%)", 0.0, 10.0, 2.0, 0.5)
            arr = {}
            for y in range(base_year + 1, latest + 1):
                if y in yearly.index and yearly.loc[y, "Months"] == 12:
                    arr[y] = {"Domestic": yearly.loc[y, "Domestic"], "International": yearly.loc[y, "International"]}
            prev_full = arr.get(latest - 1) or (
                {"Domestic": yearly.loc[latest - 1, "Domestic"], "International": yearly.loc[latest - 1, "International"]}
                if latest - 1 in yearly.index else None)
            if prev_full and latest not in arr:
                arr[latest] = {"Domestic": prev_full["Domestic"] * (1 + gd / 100),
                               "International": prev_full["International"] * (1 + gi / 100)}
            est = hotels.project_guests(ratios, arr, base_year)
            rooms = {y: s.loc[sy, "rooms"] * (1 + rooms_g / 100) ** (y - sy) for y in est.index}
            est["rooms"] = pd.Series(rooms)
            est["Guests per room"] = est["Total"] / est["rooms"]

            k = st.columns(4)
            last_y = int(est.index.max())
            ui.kpi(k[0], f"Estimated hotel guests {last_y}", ui.fmt(est.loc[last_y, "Total"]),
                   (est.loc[last_y, "Total"] / g.loc[gy, "Total"] - 1) * 100, f"vs {gy} actual", "👥", f"vs {gy}")
            ui.kpi(k[1], "International guests", ui.fmt(est.loc[last_y, "International"]), None,
                   f"{est.loc[last_y, 'International'] / est.loc[last_y, 'Total'] * 100:.0f}% of guests", "✈️")
            ui.kpi(k[2], "Rooms assumed", f"{est.loc[last_y, 'rooms']:,.0f}", None, f"+{rooms_g:.1f}% a year", "🛏️")
            ui.kpi(k[3], "Guests per room", f"{est.loc[last_y, 'Guests per room']:.0f}",
                   (est.loc[last_y, "Guests per room"] / ds.loc[gy, "Guests per room"] - 1) * 100,
                   f"{ds.loc[gy, 'Guests per room']:.0f} in {gy}", "📊", f"vs {gy}")

            fig = go.Figure()
            for vt in ("Domestic", "International"):
                fig.add_bar(x=g.index.astype(str), y=g[vt], name=f"{vt} (actual)", marker_color=ui.VT_COLORS[vt],
                            marker_line=dict(width=1, color="white"), hovertemplate="%{y:,.0f}")
                fig.add_bar(x=est.index.astype(str), y=est[vt], name=f"{vt} (estimate)",
                            marker=dict(color=ui.VT_COLORS[vt], opacity=0.35, pattern_shape="/",
                                        line=dict(width=1, color=ui.VT_COLORS[vt])), hovertemplate="%{y:,.0f}")
            fig.update_layout(barmode="stack", bargap=0.3, title="Hotel guests: actual and estimated")
            ui.show(ui.style(fig, 400))
            st.markdown(f'<div class="note">Estimate = arrivals × hotel check-ins per arrival in {base_year}. '
                        f'{latest - 1} arrivals are the published full-year figure; {latest} growth defaults to the '
                        f'full-year projection from the year-to-date data. Hotel check-ins are higher than arrivals '
                        f'because a visitor can stay in more than one hotel, and Sabah residents also stay in hotels.</div>',
                        unsafe_allow_html=True)
    ui.footer(d)


render()
