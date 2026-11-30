"""Search trends (Google Trends): online interest in Sabah as a tourist destination."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import analytics, database, search, ui

GROUP_COLORS = {"Places & nature": ui.C_DOM, "Accommodation": ui.C_INTL,
                "Trip planning & bookings": ui.C_THIRD, "Not tourism": ui.C_MUTED}
THEME_COLORS = {"Places & nature": ui.C_DOM, "Accommodation": ui.C_INTL, "Trip planning": ui.C_THIRD,
                "Parks & bookings": "#eda100", "Not tourism": ui.C_MUTED}


@st.cache_data(show_spinner=False)
def _load(version: str):
    return (database.load_latest_snapshot("search_interest"), database.load_latest_snapshot("search_regions"),
            database.load_latest_snapshot("search_queries"))


def render():
    d = ui.data()
    si, reg, q = _load(ui.data_version())
    if si.empty:
        st.warning("Search trend data has not been loaded yet.")
        return
    s = search.series(si)
    sm = search.summary(s)
    geo, kw = si["geo"].iloc[0], si["keyword"].iloc[0]
    window = f"{pd.Timestamp(si['start_date'].iloc[0]):%b %Y} - {pd.Timestamp(si['end_date'].iloc[0]):%b %Y}"


    # ---- KPI cards ------------------------------------------------------------------
    this_year = pd.Timestamp(si["end_date"].iloc[0]).year
    rising_t = q[q["list_type"] == "rising"].copy() if not q.empty else q
    if len(rising_t):
        yrs = rising_t["query"].str.extract(r"(20\d\d)")[0].astype(float)
        rising_t = rising_t[~rising_t["query"].map(search.theme).eq("Not tourism") & ~(yrs < this_year - 1)]
        rising_t = rising_t[(rising_t["breakout"] == 1) | (rising_t["change_pct"] >= 100)]
        rising_t = rising_t.sort_values(["interest", "breakout"], ascending=False)
    top_out = reg[reg["region"] != "Sabah"].sort_values("interest", ascending=False) if not reg.empty else reg
    pl0 = search.places(q) if not q.empty else pd.DataFrame()
    top_place = pl0.iloc[0]["place"].split(" (")[0].split(" /")[0] if len(pl0) else "Kundasang"
    risers = [r.title() for r in rising_t["query"].head(3)] if len(rising_t) else []
    prof0 = search.seasonal_profile(s)
    rise_txt = (", and " + ", ".join(risers[:-1]) + f" and {risers[-1]} are rising fast") if len(risers) > 1 else ""
    ui.hero("Search trends", "Sabah is on Malaysia's wish list",
            f"{top_place}'s cool highlands, island getaways and cosy homestays are what Malaysians search for "
            f"most{rise_txt}.",
            [f"<b>{top_place}</b> most searched place", f"<b>{search.MONTHS[int(prof0['mean'].idxmax()) - 1]}</b> "
             f"peak search month", f"<b>{int(q['breakout'].sum()) if not q.empty else 0}</b> breakout searches",
             f"<b>{top_out.iloc[0]['region'].replace(' Federal Territory', '')}</b> most interested after Sabah"
             if len(top_out) else ""])
    ui.section("At a glance", "Online interest", "Google Trends shows relative interest: 100 is the busiest month "
                                                 "in the period, 50 means half as many searches (as a share of all searches).")
    k = st.columns(5)
    ui.kpi(k[0], "Latest month", f"{sm['last_value']:.0f}", None, f"{sm['last_month']:%B %Y} (complete month)", "📍")
    ui.kpi(k[1], "12-month average", f"{sm['avg_12m']:.0f}", sm["change_12m"], "vs previous 12 months", "📊", "")
    ui.kpi(k[2], "Peak month", f"{sm['peak_month']:%b %Y}", None, f"index {sm['peak_value']:.0f}", "🏔️")
    ui.kpi(k[3], "Hottest rising search", rising_t.iloc[0]["query"].title() if len(rising_t) else "-", None,
           (("Breakout (+5000%)" if rising_t.iloc[0]["breakout"] else f"+{rising_t.iloc[0]['change_pct']:,.0f}%")
            + f" · interest {rising_t.iloc[0]['interest']:.0f}") if len(rising_t) else "", "🔥")
    ui.kpi(k[4], "Most interested outside Sabah", top_out.iloc[0]["region"].replace(" Federal Territory", "")
           if len(top_out) else "-", None, f"index {top_out.iloc[0]['interest']:.0f} (Sabah = 100)" if len(top_out) else "",
           "🗺️")

    tabs = st.tabs(["📈 Interest over time", "🔎 What people search", "🗺️ Where searches come from",
                    "🔗 Searches vs visitors"])

    # ---------------------------------------------------------------- over time
    with tabs[0]:
        c1, c2 = st.columns([3, 1])
        with c2:
            smooth = st.toggle("12-month average", value=True, key="se_smooth")
            marks = st.toggle("Mark peak & low", value=True, key="se_marks")
        full, part = s[s["partial"] == 0], s[s["partial"] == 1]
        fig = go.Figure()
        fig.add_scatter(x=full.index, y=full["interest"], name="Search interest", mode="lines+markers",
                        line=dict(color=ui.C_DOM, width=2.5), marker=dict(size=6), fill="tozeroy",
                        fillcolor="rgba(42,120,214,0.08)", hovertemplate="%{x|%b %Y}: %{y:.0f}<extra></extra>")
        if len(part):
            for p in part.index:      # connect partial months with a dotted segment
                nb = full.index[full.index < p].max() if (full.index < p).any() else full.index[full.index > p].min()
                fig.add_scatter(x=[nb, p], y=[full.loc[nb, "interest"], part.loc[p, "interest"]], mode="lines+markers",
                                line=dict(color=ui.C_DOM, width=2, dash="dot"), marker=dict(size=6, symbol="circle-open"),
                                name="Partial month", showlegend=bool(p == part.index[-1]),
                                hovertemplate="%{x|%b %Y}: %{y:.0f} (partial month)<extra></extra>")
        if smooth:
            fig.add_scatter(x=s.index, y=s["rolling 12m"], name="12-month average", mode="lines",
                            line=dict(color=ui.C_INTL, width=3), hovertemplate="%{y:.1f}<extra>12-month avg</extra>")
        if marks:
            for t, lbl in ((sm["peak_month"], "Peak"), (sm["low_month"], "Low")):
                fig.add_annotation(x=t, y=s.loc[t, "interest"], text=f"{lbl}: {t:%b %Y} ({s.loc[t, 'interest']:.0f})",
                                   showarrow=True, arrowhead=0, ay=-22 if lbl == "Peak" else 30, ax=0,
                                   font=dict(size=12, color=ui.C_INK2), bgcolor="rgba(255,255,255,0.85)")
        fig.update_yaxes(range=[0, 118], title="Interest (0-100)")
        fig.update_xaxes(rangeselector=dict(x=1, xanchor="right", y=1.02, yanchor="bottom", buttons=[dict(count=1, label="1y", step="year", stepmode="backward"),
                                                      dict(count=2, label="2y", step="year", stepmode="backward"),
                                                      dict(step="all", label="All")]))
        with c1:
            ui.show(ui.style(fig, 420))
        with c2:
            st.markdown(f"<div class='note'>Trend: <b>{sm['trend_per_year']:+.1f}</b> index points per year.<br><br>"
                        f"Dotted = month not complete when the data was exported.</div>", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            prof = search.seasonal_profile(s)
            fig = go.Figure(go.Bar(x=prof["month_name"], y=prof["mean"],
                                   marker_color=np.where(prof["mean"] >= 100, ui.C_DOM, ui.C_MUTED),
                                   text=prof["mean"].round(0), textposition="outside", cliponaxis=False,
                                   hovertemplate="%{x}: %{y:.0f} (average of %{customdata} years)<extra></extra>",
                                   customdata=prof["count"]))
            fig.add_hline(y=100, line_dash="dot", line_color="gray")
            fig.update_yaxes(range=[0, prof["mean"].max() * 1.18])
            fig.update_layout(title="Seasonal pattern (100 = average month of the year)")
            ui.show(ui.style(fig, 340, legend=False))
        with c2:
            h = search.heatmap(s)
            fig = px.imshow(h, color_continuous_scale=ui.SEQ, aspect="auto", text_auto=".0f",
                            labels=dict(color="Interest"))
            fig.update_traces(hovertemplate="%{x} %{y}: %{z:.0f}<extra></extra>")
            fig.update_yaxes(dtick=1)
            fig.update_layout(title="Interest by year and month")
            ui.show(ui.style(fig, 340, legend=False, hover="closest"))
        best = prof["mean"].idxmax()
        why = (", the month Malaysia announced its borders would reopen (1 April 2022)"
               if sm["peak_month"] == pd.Timestamp("2022-03-01") else "")
        ui.insight(f"Interest peaked in <b>{sm['peak_month']:%B %Y}</b>{why}, and has eased since ({sm['trend_per_year']:+.1f} points a year). "
                   f"The last 12 months are {'steady' if abs(sm['change_12m'] or 0) < 3 else 'changing'} "
                   f"({sm['change_12m']:+.1f}%). Searches are highest in <b>{search.MONTHS[best - 1]}</b>, "
                   f"which suits planning trips for the school holidays.", "📈")

    # ---------------------------------------------------------------- what people search
    with tabs[1]:
        if q.empty:
            st.info("Related-search data not loaded.")
        else:
            lt = st.segmented_control("List", ["Top searches", "Rising searches"], default="Top searches",
                                      key="se_list") or "Top searches"
            lt_key = "top" if lt.startswith("Top") else "rising"
            ql = search.queries(q[q["list_type"] == lt_key])
            c1, c2 = st.columns([3, 2])
            with c1:
                ql["size"] = ql["interest"].clip(lower=1)
                fig = px.treemap(ql, path=[px.Constant(lt), "theme", "query"], values="size", color="theme",
                                 color_discrete_map={**THEME_COLORS, "(?)": "#f1f1ee"},
                                 custom_data=["interest", "change_label"])
                fig.update_traces(texttemplate="<b>%{label}</b><br>%{customdata[1]}",
                                  hovertemplate="<b>%{label}</b><br>interest %{customdata[0]}<br>%{customdata[1]}"
                                                "<extra></extra>", marker=dict(line=dict(width=2, color="white")))
                fig.update_layout(title="Related searches by theme (box size = search interest). Click to zoom")
                ui.show(ui.style(fig, 480, legend=False, hover="closest"))
            with c2:
                ts = search.theme_share(q, lt_key)
                fig = go.Figure(go.Bar(x=ts["share %"], y=ts["theme"], orientation="h",
                                       marker_color=[THEME_COLORS[t] for t in ts["theme"]],
                                       text=ts["share %"].map("{:.0f}%".format), textposition="outside",
                                       cliponaxis=False, customdata=ts["queries"],
                                       hovertemplate="%{y}: %{x:.1f}% of interest (%{customdata} searches)<extra></extra>"))
                fig.update_yaxes(categoryorder="total ascending")
                fig.update_xaxes(range=[0, ts["share %"].max() * 1.2], ticksuffix="%")
                fig.update_layout(title="Share of search interest by theme")
                ui.show(ui.style(fig, 260, legend=False, hover="closest"))
                br = ql[ql["breakout"] == 1]
                if len(br):
                    st.markdown("**🔥 Breakout searches** (grew more than 5,000%)")
                    st.markdown(" ".join(f"<span class='pill up' style='margin:3px 4px 0 0'>{x}</span>"
                                         for x in br["query"]), unsafe_allow_html=True)

            ui.section("Momentum", "Big and growing, or fading?",
                       "Each dot is a related search: further right = more searched, higher = growing faster. "
                       "Breakout searches are drawn at the top.")
            mq = search.merged_queries(q)
            mq = mq[mq["group"] != "Not tourism"] if st.toggle("Hide non-tourism searches (football, universities)",
                                                              value=True, key="se_hide") else mq
            cap = max(300, (mq["change_pct"].max() if mq["change_pct"].notna().any() else 300))
            mq["y"] = np.where(mq["breakout"] == 1, cap * 1.25, mq["change_pct"]).astype(float)
            mq["y_plot"] = np.sign(mq["y"]) * np.log10(1 + mq["y"].abs())   # symmetric log scale
            mq["x_plot"] = mq["interest"].clip(lower=1)
            fig = go.Figure()
            for grp, color in GROUP_COLORS.items():
                g = mq[mq["group"] == grp]
                if g.empty:
                    continue
                fig.add_scatter(x=g["x_plot"], y=g["y_plot"], mode="markers", name=grp,
                                marker=dict(size=11 + g["interest"] / 6, color=color, opacity=0.85,
                                            line=dict(width=2, color="white")),
                                customdata=np.stack([g["query"], g["change_label"], g["interest"]], axis=1),
                                hovertemplate="<b>%{customdata[0]}</b><br>interest %{customdata[2]}"
                                              "<br>change %{customdata[1]}<extra></extra>")
            n_lab = st.slider("Label the top N searches", 0, 20, 9, key="se_nlab")
            lab = mq.assign(score=mq["interest"] * (1 + mq["y"].clip(lower=0) / 100))
            lab = lab.assign(bx=np.round(np.log10(lab["x_plot"]) * 6), by=np.round(lab["y_plot"] * 3))
            lab = lab.sort_values("score", ascending=False).drop_duplicates(["bx", "by"]).head(n_lab)
            lab = lab.sort_values(["by", "bx"])
            lab["stagger"] = lab.groupby("by").cumcount() % 2      # alternate heights within a row
            for r in lab.itertuples():
                fig.add_annotation(x=np.log10(r.x_plot), y=r.y_plot, text=r.query, showarrow=True, arrowhead=0,
                                   arrowwidth=1, arrowcolor="rgba(82,81,78,0.5)", ax=0, ay=-20 - 18 * r.stagger,
                                   font=dict(size=11, color=ui.C_INK2), bgcolor="rgba(255,255,255,0.8)")
            ticks = [-60, -20, 0, 20, 100, 500, 1000]
            fig.update_yaxes(tickvals=[np.sign(t) * np.log10(1 + abs(t)) for t in ticks] + [np.log10(1 + cap * 1.25)],
                             ticktext=[f"{t:+d}%" if t else "0%" for t in ticks] + ["Breakout"],
                             title="Change in interest (vs previous period)", zeroline=True,
                             zerolinecolor="rgba(128,128,128,0.5)")
            ui.log_axis(fig, 1, 100)
            fig.update_xaxes(title="Search interest (log scale)")
            fig.add_annotation(x=np.log10(80), y=np.log10(1 + cap), text="BIG & GROWING", showarrow=False,
                               font=dict(size=11, color=ui.C_INK2))
            fig.add_annotation(x=np.log10(80), y=-np.log10(1 + 50), text="BIG BUT FADING", showarrow=False,
                               font=dict(size=11, color=ui.C_INK2))
            ui.show(ui.style(fig, 520, hover="closest"))

            ui.section("Places", "Which places in Sabah do people search for?",
                       "Places named in related searches. Bubble size = interest of that place's most-searched query.")
            pl = search.places(q)
            if not pl.empty:
                c1, c2 = st.columns([3, 2])
                with c1:
                    top5 = set(pl.head(5)["place"])
                    fig = go.Figure(go.Scattergeo(
                        lon=pl["lon"], lat=pl["lat"], text=pl["place"], mode="markers+text",
                        texttemplate=[p.split(" (")[0].split(" /")[0] if p in top5 else "" for p in pl["place"]],
                        textposition=["middle left" if p.startswith("Kota Kinabalu") else "middle right"
                                      for p in pl["place"]], textfont=dict(size=12, color=ui.C_INK),
                        marker=dict(size=10 + pl["interest"] / 3, color=np.where(pl["rising"], ui.C_INTL, ui.C_DOM),
                                    opacity=0.8, line=dict(width=2, color="white")),
                        customdata=np.stack([pl["top_query"], pl["interest"], pl["queries"]], axis=1),
                        hovertemplate="<b>%{text}</b><br>top search: %{customdata[0]} (%{customdata[1]})"
                                      "<br>%{customdata[2]} related searches<extra></extra>"))
                    fig.update_geos(resolution=50, showcountries=True, countrycolor="rgba(128,128,128,0.4)",
                                    showland=True, landcolor="#eef3ea", showocean=True, oceancolor="#e3eff6",
                                    showcoastlines=True, coastlinecolor="rgba(80,80,80,0.4)", showframe=False,
                                    lataxis_range=[3.9, 7.4], lonaxis_range=[115.2, 119.4], projection_type="mercator")
                    ui.show(ui.style(fig, 470, legend=False, hover="closest"))
                    st.markdown("<div class='note'>Orange = at least one related search is rising; blue = steady or "
                                "falling. The top 5 are labelled; hover for the others. Locations are approximate."
                                "</div>", unsafe_allow_html=True)
                with c2:
                    pls = pl.sort_values("interest")
                    fig = go.Figure(go.Bar(x=pls["interest"], y=pls["place"], orientation="h",
                                           marker_color=np.where(pls["rising"], ui.C_INTL, ui.C_DOM),
                                           text=pls["interest"].round(0), textposition="outside", cliponaxis=False,
                                           customdata=pls["top_query"],
                                           hovertemplate="%{y}: %{x} (%{customdata})<extra></extra>"))
                    fig.update_xaxes(range=[0, pls["interest"].max() * 1.15])
                    fig.update_layout(title="Most-searched places")
                    ui.show(ui.style(fig, 470, legend=False, hover="closest"))
            acc = mq[mq["theme"] == "Accommodation"] if not mq.empty else mq
            homestay = acc[acc["query"].str.contains("homestay")]["interest"].max()
            hotel = acc[acc["query"].str.contains("hotel")]["interest"].max()
            if pd.notna(homestay) and pd.notna(hotel):
                ui.insight(f"People search for <b>homestays</b> (top query interest {homestay:.0f}) more than "
                           f"<b>hotels</b> ({hotel:.0f}), especially around Kundasang. Sabah has hundreds of registered "
                           f"homestay and accommodation premises (see the Hotels page). Rising searches for Sabah Parks "
                           f"reservations, Semporna and Club Med point to nature and resort trips.", "🏡")

    # ---------------------------------------------------------------- regions
    with tabs[2]:
        if reg.empty:
            st.info("Regional data not loaded.")
        else:
            r = reg.sort_values("interest")
            colors = [ui.C_INTL if x == "Sabah" else ui.C_THIRD if x in ("Labuan Federal Territory", "Sarawak")
                      else ui.C_DOM for x in r["region"]]
            c1, c2 = st.columns([3, 2])
            with c1:
                fig = go.Figure(go.Bar(x=r["interest"], y=r["region"].str.replace("Federal Territory of ", "")
                                       .str.replace(" Federal Territory", ""), orientation="h", marker_color=colors,
                                       text=r["interest"].round(0), textposition="outside", cliponaxis=False,
                                       hovertemplate="%{y}: %{x}<extra></extra>"))
                fig.update_xaxes(range=[0, 112])
                fig.update_layout(title="Search interest by state (100 = state with the highest share of searches)")
                ui.show(ui.style(fig, 520, legend=False, hover="closest"))
            with c2:
                pen = reg[~reg["region"].isin(["Sabah", "Labuan Federal Territory", "Sarawak"])]["interest"]
                st.markdown("&nbsp;")
                ui.kpi(st, "Sabah", "100", None, "searches about Sabah are most common inside Sabah", "🏝️")
                st.write("")
                ui.kpi(st, "Borneo neighbours", f"{reg.loc[reg['region'] == 'Labuan Federal Territory', 'interest'].sum():.0f} / "
                       f"{reg.loc[reg['region'] == 'Sarawak', 'interest'].sum():.0f}", None, "Labuan / Sarawak", "🌴")
                st.write("")
                ui.kpi(st, "Peninsular states", f"{pen.min():.0f}-{pen.max():.0f}", None,
                       "relative interest, all much lower", "🏙️")
            trips = d["ind"][d["ind"]["indicator"] == "Domestic tourism trips"].sort_values("year")
            dosm = (f", which fits DOSM's survey: Sabah residents made {trips['value'].iloc[-1] / 1e6:.1f} million "
                    f"tourism trips within the state in {int(trips['year'].iloc[-1])}") if len(trips) else ""
            ui.insight(f"Interest is concentrated in <b>Sabah itself</b> and its Borneo neighbours (Labuan, Sarawak). "
                       f"Peninsular states score only {pen.min():.0f}-{pen.max():.0f}. Much of the online interest comes "
                       f"from Sabahans planning local trips (Kundasang, islands, homestays){dosm}. Promotion in the "
                       f"Peninsula is the bigger growth opportunity.", "🗺️")
            st.markdown("<div class='note'>Google Trends regional values are the share of all searches in that state "
                        "that were about this topic, scaled so the top state = 100. They are not search counts.</div>",
                        unsafe_allow_html=True)

    # ---------------------------------------------------------------- searches vs visitors
    with tabs[3]:
        av = search.annual_vs_arrivals(s, d["yearly"])
        if len(av) < 2:
            st.info("Needs at least two complete years covered by both search data and arrivals.")
        else:
            base = int(av.index.min())
            ix = av[["Search interest", "Domestic", "International"]].div(av.loc[base, ["Search interest", "Domestic",
                                                                                    "International"]]) * 100
            fig = go.Figure()
            for col, name, color in (("Search interest", "Google search interest (Malaysia)", ui.C_THIRD),
                                     ("Domestic", "Malaysian visitor arrivals", ui.C_DOM),
                                     ("International", "International visitor arrivals", ui.C_INTL)):
                fig.add_scatter(x=ix.index.astype(str), y=ix[col], name=name, mode="lines+markers",
                                line=dict(color=color, width=3), marker=dict(size=10),
                                hovertemplate="%{y:.0f}<extra>" + name + "</extra>")
            fig.add_hline(y=100, line_dash="dot", line_color="gray")
            fig.update_layout(title=f"Search interest vs arrivals, indexed ({base} = 100)")
            c1, c2 = st.columns([3, 2])
            with c1:
                ui.show(ui.style(fig, 400))
            with c2:
                st.dataframe(av[["Search interest", "Domestic", "International"]].round(1), width="stretch",
                             column_config={"Domestic": st.column_config.NumberColumn("Malaysian arrivals", format="%d"),
                                            "International": st.column_config.NumberColumn("International", format="%d"),
                                            "Search interest": st.column_config.NumberColumn("Avg search index",
                                                                                             format="%.1f")})
                corr = av["Search interest"].corr(av["Domestic"])
                st.markdown(f"<div class='note'>Correlation with Malaysian arrivals: <b>{corr:+.2f}</b> "
                            f"({len(av)} years only, so treat it as indicative).</div>", unsafe_allow_html=True)
            ui.insight("Arrivals kept rising while the search index eased. The index measures Sabah's <b>share</b> of "
                       "all Google searches in Malaysia, and total searching keeps growing, so a lower share can still "
                       "mean the same or more searches. It also shows that trip planning moved beyond Google Search "
                       "(social media, booking apps, travel agents). Search data is best used for <b>what</b> people "
                       "want (places, homestays, packages) and <b>when</b> they plan, not to count visitors.", "🔗")
            mt = analytics.monthly_totals(d["monthly"]) if not d["monthly"].empty else pd.DataFrame()
            lc = search.lag_correlation(s, mt["Domestic"]) if not mt.empty else None
            if lc is not None:
                st.dataframe(lc, hide_index=True)
            else:
                st.markdown(f"<div class='note'>Month-by-month lead/lag analysis (do searches rise 1-3 months before "
                            f"arrivals?) switches on when 12+ months of monthly arrivals overlap the search data "
                            f"({len(mt)} months available now).</div>", unsafe_allow_html=True)
    ui.footer(d)


render()
