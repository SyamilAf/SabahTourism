"""Visitor markets: nationality, region, growth and market race."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import analytics, ui



def render():
    d = ui.data()
    mk, monthly, annual, yearly = d["markets"], d["monthly"], d["annual"], d["yearly"]
    if mk.empty:
        st.warning("No visitor data loaded yet.")
        return
    latest_y = int(yearly.index.max())
    hv = analytics.headline(monthly, annual, latest_y)
    lab_latest = mk.loc[mk["year"] == latest_y, "label"].iloc[0]
    top3 = mk[mk["label"] == lab_latest].groupby("country")["arrivals"].sum()
    top3 = top3[~top3.index.str.startswith("Other")].nlargest(3).index.tolist()
    names = ", ".join(top3[:-1]) + f" and {top3[-1]}" if len(top3) > 1 else "".join(top3)
    chips = [f"<b>{ui.fmt(hv['international'])}</b> international visitors",
             f"<b>{ui.fmt(hv['domestic'])}</b> Malaysian visitors"]
    if hv["fastest"]:
        chips.append(f"<b>{hv['fastest'][0]}</b> fastest growing ({hv['fastest'][1]:+.0f}%)")
    ui.hero("Visitors", "The world comes to Sabah",
            f"{names} lead the way in {hv['period']}, and {hv['top_market']} alone brings "
            f"{hv['top_market_share']:.0f}% of all international visitors.", chips)

    labels = list(dict.fromkeys(mk.sort_values("year")["label"]))
    c1, c2 = st.columns([2, 3])
    sel = c1.selectbox("Period", labels[::-1], key="vis_period")
    year = int(mk.loc[mk["label"] == sel, "year"].iloc[0])
    cur = mk[mk["label"] == sel].groupby(["country", "region"], as_index=False)["arrivals"].sum()
    is_ytd = yearly.loc[year, "Months"] < 12
    prev = analytics.same_period_previous(monthly, annual, year) if is_ytd else None
    if prev is None:
        p = mk[(mk["year"] == year - 1) & ~mk["label"].str.contains("YTD")]
        prev_country = p.groupby("country")["arrivals"].sum() if not p.empty else pd.Series(dtype=float)
        prev_label = str(year - 1)
    else:
        prev_country = prev["by_country"].groupby(level=0).sum()
        prev_label = f"{year - 1} same months"
    c2.markdown(f"<div class='note' style='margin-top:34px'>Growth is compared with <b>{prev_label}</b>. "
                f"Totals: <b>{ui.fmt(cur['arrivals'].sum())}</b> international visitors in {sel}.</div>",
                unsafe_allow_html=True)

    # ---- treemap + mix ------------------------------------------------------
    ui.section("Market mix", "Regions and nationalities", "Click a region to drill down; click the centre to go back.")
    c1, c2 = st.columns([3, 2])
    with c1:
        t = cur[cur["arrivals"] > 0].copy()
        pc = t["country"].map(prev_country)
        t["growth"] = np.where(pc > 0, (t["arrivals"] / pc - 1) * 100, np.nan)
        fig = px.treemap(t, path=[px.Constant("All international"), "region", "country"], values="arrivals",
                         color="region", color_discrete_map=ui.REGION_COLORS, custom_data=["growth"])
        fig.update_traces(texttemplate="<b>%{label}</b><br>%{value:,}<br>%{percentRoot:.1%}",
                          hovertemplate="<b>%{label}</b><br>%{value:,} visitors<br>%{percentRoot:.1%} of total"
                                        "<extra></extra>", marker=dict(line=dict(width=2, color="white")))
        ui.show(ui.style(fig, 470, legend=False, hover="closest"))
    with c2:
        y = yearly.copy()
        mix = pd.DataFrame({"year": [f"{i}{'' if m == 12 else '*'}" for i, m in zip(y.index, y["Months"])],
                            "Malaysian": y["Domestic"] / y["Total"] * 100,
                            "International": y["International"] / y["Total"] * 100})
        fig = go.Figure()
        fig.add_bar(y=mix["year"], x=mix["Malaysian"], name="Malaysian", orientation="h", marker_color=ui.C_DOM,
                    text=mix["Malaysian"].map("{:.0f}%".format), textposition="inside", insidetextfont_color="white")
        fig.add_bar(y=mix["year"], x=mix["International"], name="International", orientation="h",
                    marker_color=ui.C_INTL, text=mix["International"].map("{:.0f}%".format),
                    textposition="inside", insidetextfont_color="white")
        fig.update_traces(hovertemplate="%{x:.1f}%", marker_line=dict(width=1, color="white"))
        fig.update_layout(barmode="stack", title="Malaysian vs international share", bargap=0.25)
        fig.update_xaxes(ticksuffix="%", range=[0, 100])
        fig.update_yaxes(autorange="reversed")
        ui.show(ui.style(fig, 470, hover="y unified"))

    # ---- dumbbell: growth by market -----------------------------------------
    ui.section("Growth", f"Which markets grew in {sel}?",
               f"Each row shows {prev_label} (grey) and {sel} (orange). Sort and size the list below.")
    f1, f2 = st.columns([1, 2])
    n = f1.slider("Number of markets", 5, 25, 12, key="vis_n")
    sort = f2.radio("Sort by", ["Visitors", "Growth %", "Change in visitors"], horizontal=True, key="vis_sort")
    cmp_ = cur.groupby("country", as_index=False)["arrivals"].sum()
    cmp_["previous"] = cmp_["country"].map(prev_country)
    cmp_ = cmp_.dropna(subset=["previous"])
    cmp_ = cmp_[~cmp_["country"].str.startswith("Other")]
    cmp_["change"] = cmp_["arrivals"] - cmp_["previous"]
    cmp_["growth %"] = np.where(cmp_["previous"] > 0, cmp_["change"] / cmp_["previous"] * 100, np.nan)
    top = cmp_.nlargest(n, "arrivals")
    key = {"Visitors": "arrivals", "Growth %": "growth %", "Change in visitors": "change"}[sort]
    top = top.sort_values(key)
    if top.empty:
        st.info("No comparable previous period for this selection.")
    else:
        fig = go.Figure()
        for r in top.itertuples():
            fig.add_shape(type="line", x0=r.previous, x1=r.arrivals, y0=r.country, y1=r.country,
                          line=dict(color=ui.C_MUTED, width=3))
        fig.add_scatter(x=top["previous"], y=top["country"], mode="markers", name=prev_label,
                        marker=dict(size=12, color=ui.C_MUTED, line=dict(width=2, color="white")),
                        hovertemplate="%{y}: %{x:,.0f}<extra>" + prev_label + "</extra>")
        fig.add_scatter(x=top["arrivals"], y=top["country"], mode="markers", name=sel,
                        marker=dict(size=14, color=ui.C_INTL, line=dict(width=2, color="white")),
                        hovertemplate="%{y}: %{x:,.0f}<extra>" + sel + "</extra>")
        logx = st.toggle("Log scale (makes smaller markets readable)", value=True, key="vis_log")
        right = np.maximum(top["arrivals"], top["previous"])
        fig.add_scatter(x=right * (1.12 if logx else 1) + (0 if logx else right.max() * 0.02), y=top["country"],
                        mode="text", text=top["growth %"].map(lambda v: "" if np.isnan(v) else f"{v:+.0f}%"),
                        textposition="middle right", textfont=dict(size=12, color=ui.C_INK2), showlegend=False,
                        hoverinfo="skip")
        if logx:
            ui.log_axis(fig, min(top["previous"].min(), top["arrivals"].min()), right.max() * 1.5)
        fig.update_xaxes(title="Visitors")
        ui.show(ui.style(fig, 32 * len(top) + 110, hover="closest"))
        best = cmp_[cmp_["previous"] >= 5000].sort_values("growth %")
        if len(best):
            ui.insight(f"Fastest growing large market: <b>{best.iloc[-1]['country']}</b> "
                       f"({best.iloc[-1]['growth %']:+.1f}%). Biggest decline: <b>{best.iloc[0]['country']}</b> "
                       f"({best.iloc[0]['growth %']:+.1f}%).", "📊")

    # ---- market race ----------------------------------------------------------
    ui.section("Market race", "How the top markets changed year by year",
               "Press ▶ to play the animation, or drag the slider under the chart.")
    full = mk.copy()
    top_c = full[full["year"] == full["year"].max()].groupby("country")["arrivals"].sum()
    top_c = top_c[~top_c.index.str.startswith("Other")].nlargest(10).index
    race = full[full["country"].isin(top_c)].groupby(["label", "year", "country"], as_index=False)["arrivals"].sum()
    race = race.sort_values(["year", "arrivals"])
    fig = px.bar(race, x="arrivals", y="country", animation_frame="label", orientation="h",
                 range_x=[0, race["arrivals"].max() * 1.12], text="arrivals",
                 color_discrete_sequence=[ui.C_INTL], labels={"arrivals": "Visitors", "country": ""})
    fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", hovertemplate="%{y}: %{x:,.0f}<extra></extra>")
    fig.update_yaxes(categoryorder="total ascending")
    fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 900
    fig.layout.updatemenus[0].buttons[0].args[1]["transition"]["duration"] = 500
    ui.show(ui.style(fig, 480, legend=False, hover="closest"))
    st.markdown("<div class='note'>The latest year is year-to-date, so its bars are shorter than full years.</div>",
                unsafe_allow_html=True)

    # ---- region trend -----------------------------------------------------------
    ui.section("Regions", "Market composition over time")
    reg = mk.groupby(["label", "year", "region"], as_index=False)["arrivals"].sum()
    top_r = reg.groupby("region")["arrivals"].sum().nlargest(3).index.tolist()
    reg["group"] = np.where(reg["region"].isin(top_r), reg["region"], "All other regions")
    reg = reg.groupby(["label", "year", "group"], as_index=False)["arrivals"].sum().sort_values("year")
    reg["share"] = reg["arrivals"] / reg.groupby("label")["arrivals"].transform("sum") * 100
    fig = px.bar(reg, x="label", y="share", color="group", category_orders={"group": top_r + ["All other regions"]},
                 color_discrete_map={**ui.REGION_COLORS, "All other regions": ui.C_MUTED}, labels={"share": "Share of international visitors (%)",
                                                                "label": ""}, custom_data=["arrivals"])
    fig.update_traces(hovertemplate="%{y:.1f}% (%{customdata[0]:,.0f})", marker_line=dict(width=1, color="white"))
    fig.update_yaxes(ticksuffix="%")
    ui.show(ui.style(fig, 380))

    with st.expander("📋 Full table for this period"):
        tbl = cur.merge(cmp_[["country", "previous", "growth %"]], on="country", how="left")
        tbl["share %"] = tbl["arrivals"] / tbl["arrivals"].sum() * 100
        st.dataframe(tbl.sort_values("arrivals", ascending=False), hide_index=True, width="stretch",
                     column_config={"arrivals": st.column_config.NumberColumn("Visitors", format="%d"),
                                    "previous": st.column_config.NumberColumn(prev_label, format="%d"),
                                    "growth %": st.column_config.NumberColumn("Growth", format="%+.1f%%"),
                                    "share %": st.column_config.ProgressColumn("Share", format="%.1f%%",
                                                                                min_value=0, max_value=100)})
    ui.footer(d)


render()
