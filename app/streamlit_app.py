"""Vigilancia: EPA enforcement at Chicago facilities, EJ neighborhoods against the rest of the city.

Run with: uv run streamlit run app/streamlit_app.py
Reads app/files, written by scripts/11_app_files.py.
"""

import json
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

FILES = Path(__file__).parent / "files"
EJ, REST = "EJ neighborhoods", "Rest of the city"
BLUE, ORANGE = "#257de0", "#f47230"  # categorical slots 1 and 2: EJ, rest of the city
RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # one-hue sequential ramp, low to high
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
GROUP = alt.Scale(domain=[EJ, REST], range=[BLUE, ORANGE])

st.set_page_config(page_title="Vigilancia: Chicago enforcement map", layout="wide")


@st.cache_data
def load(stamp):  # stamp: file modification times, so rebuilt files are read again
    geo = json.loads((FILES / "tracts.geojson").read_text())
    read = lambda f: pd.read_csv(FILES / f)
    return (geo, read("facilities.csv"), read("by_burden.csv"), read("comparisons.csv"), read("sites.csv"),
            read("penalties.csv"), read("water_permits.csv"), json.loads((FILES / "summary.json").read_text()))


geo, fac, by, comp, sites, pens, water, summ = load(tuple(p.stat().st_mtime for p in sorted(FILES.iterdir())))
pct = lambda x: f"{x:.0%}"
yes_no = lambda b: "yes" if b else "no"

# --- Header ---
st.title("Vigilancia")
st.markdown("**When an environmental violation is found at a Chicago facility, what happens next, "
            "and does it depend on the neighborhood?**")
st.caption(f"U.S. EPA and Illinois EPA records for air, water and hazardous waste facilities, 2010 to {summ['data_through']}. "
           "EJ neighborhoods are the tracts the city's 2023 Environmental Justice Index marks as most burdened: "
           f"{summ['tracts']['ej']} of {summ['tracts']['ej'] + summ['tracts']['other']} tracts, "
           f"{summ['residents']['ej']:,} residents.")

cols = st.columns(4)
heads = [
    ("Facilities inspected since 2010", pct(summ["inspected"]["ej"]), pct(summ["inspected"]["other"])),
    ("Inspections per 1,000 residents", f"{summ['per_1k']['ej']:.2f}", f"{summ['per_1k']['other']:.2f}"),
    ("Violating sites that paid a penalty", pct(summ["penalized"]["ej"]), pct(summ["penalized"]["other"])),
    ("Water violators never acted on within a year",
     f"{summ['water_never_n']['ej']} of {summ['water_permits_n']['ej']}",
     f"{summ['water_never_n']['other']} of {summ['water_permits_n']['other']}"),
]
for c, (label, a, b) in zip(cols, heads):
    with c:
        st.metric(label, a)
        st.caption(f"in EJ neighborhoods, against **{b}** in the rest of the city")

tab_map, tab_cmp, tab_sites, tab_about = st.tabs(["Map", "EJ neighborhoods and the rest", "Sites", "About the data"])

# --- Map ---
with tab_map:
    c1, c2, c3 = st.columns([2.3, 2, 1.5])
    shade = c1.radio("Shade tracts by", ["EJ neighborhoods", "Pollution burden", "Inspections per 1,000"],
                     horizontal=True)
    show = c2.radio("Facilities", ["With a violation since 2010", "All", "None"], horizontal=True)
    programs = c3.multiselect("Programs", ["air", "water", "hazardous waste"], default=["air", "water", "hazardous waste"])

    feats = geo["features"]
    if shade == "Pollution burden":
        vals = sorted(f["properties"]["burden"] for f in feats)
        cuts = [vals[int(len(vals) * q / 5)] for q in range(1, 5)]
        legend_title, legend = "Pollution burden score, by fifth of tracts", [f"{i}" for i in ["lowest", "2", "3", "4", "highest"]]
        key = "burden"
    elif shade == "Inspections per 1,000":
        cuts = [0.0001, 0.5, 1, 3]
        legend_title, legend = "Inspections per 1,000 residents since 2010", ["none", "under 0.5", "0.5 to 1", "1 to 3", "3 or more"]
        key = "per_1k"
    for f in feats:
        p = f["properties"]
        if shade == "EJ neighborhoods":
            p["fill"] = [51, 140, 237, 150] if p["ej"] else [194, 194, 194, 90]
        else:
            v = p[key] or 0
            step = sum(v >= c for c in cuts)
            h = RAMP[step].lstrip("#")
            p["fill"] = [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [170]
        # Streamlit escapes HTML inside values, so the tooltip template holds the markup and these hold plain text
        p.update(t1=f"{p['area']}, tract {p['GEOID'][5:]}",
                 t2=f"EJ neighborhood: {yes_no(p['ej'])} · pollution burden fifth: {p['burden_q']} of 5",
                 t3=f"Residents: {p['population']:,} · facilities: {p['facilities']}",
                 t4=f"Inspections since 2010: {p['inspections']} ({p['per_1k']:.2f} per 1,000 residents)",
                 t5=f"Violation cases since 2010: {p['cases']}")

    layers = [pdk.Layer("GeoJsonLayer", geo, pickable=True, stroked=True, filled=True, get_fill_color="properties.fill",
                        get_line_color=[255, 255, 255, 200], line_width_min_pixels=0.5, auto_highlight=True,
                        highlight_color=[25, 25, 25, 50])]
    f = fac[fac["programs"].fillna("").apply(lambda s: any(p in s for p in programs))]
    if show == "With a violation since 2010":
        f = f[f["cases"] > 0]
    if show != "None" and len(f):
        f = f.copy()
        f["fill"] = f["inspected"].map(lambda i: [25, 25, 25, 235] if i else [255, 255, 255, 235])
        f["line"] = f["inspected"].map(lambda i: [255, 255, 255, 255] if i else [25, 25, 25, 255])  # ring keeps dots visible on dark tracts
        f["radius"] = 4 + f["cases"].clip(upper=16) * 0.6
        f["t1"] = f["name"]
        f["t2"] = f["area"] + " · " + f["programs"]
        f["t3"] = "EJ neighborhood: " + f["ej"].map(yes_no)
        f["t4"] = "Inspections since 2010: " + f["inspections"].astype(str) + " · violation cases: " + f["cases"].astype(str)
        f["t5"] = "Penalties since 2010: " + f["penalties"].astype(str) + f.apply(
            lambda r: f" (${r['penalty_total']:,.0f})" if r["penalties"] else "", axis=1)
        cols_out = ["lon", "lat", "fill", "line", "radius", "t1", "t2", "t3", "t4", "t5"]
        # pydeck reads plain strings as expressions: constants need inner quotes ('pixels')
        layers.append(pdk.Layer("ScatterplotLayer", f[cols_out], get_position="[lon, lat]", get_fill_color="fill",
                                get_line_color="line", stroked=True, line_width_min_pixels=1.5,
                                get_radius="radius", radius_units="'pixels'", pickable=True))
    st.pydeck_chart(pdk.Deck(layers=layers, map_style=pdk.map_styles.CARTO_LIGHT,
                             initial_view_state=pdk.ViewState(latitude=41.83, longitude=-87.70, zoom=10),
                             tooltip={"html": "<b>{t1}</b><br>{t2}<br>{t3}<br>{t4}<br>{t5}",
                                      "style": {"backgroundColor": "white", "color": INK, "fontSize": "13px", "maxWidth": "340px",
                                                "whiteSpace": "normal", "border": "1px solid rgba(11,11,11,0.10)"}}),
                    height=640)

    sw = lambda color, border="none": (f"<span style='display:inline-block;width:12px;height:12px;background:{color};"
                                      f"border:{border};margin:0 6px -1px 14px;border-radius:2px'></span>")
    dot = lambda color: (f"<span style='display:inline-block;width:11px;height:11px;background:{color};border:1.5px solid {INK};"
                         "border-radius:50%;margin:0 6px -1px 14px'></span>")
    if shade == "EJ neighborhoods":
        tracts_html = f"{sw('#338ced')}EJ neighborhood{sw('#efefef', '1px solid #c2c2c2')}Rest of the city"
    else:
        tracts_html = f"<span style='color:{INK2}'>{legend_title}:</span>" + "".join(
            f"{sw(c)}{label}" for c, label in zip(RAMP, legend))
    dots_html = "" if show == "None" else (f"<br><span style='color:{INK2}'>Facilities:</span>{dot(INK)}inspected since 2010"
                                           f"{dot('#ffffff')}never inspected · larger dot, more violation cases")
    st.markdown(f"<div style='font-size:14px;line-height:2'>{tracts_html}{dots_html}</div>", unsafe_allow_html=True)
    st.caption(f"Showing {len(f) if show != 'None' else 0:,} facilities. Hover a tract or a facility for its numbers. "
               "Inspections cover facilities active today.")

# --- Comparisons ---
with tab_cmp:
    st.subheader("Key comparisons")
    st.caption("Share in each group, with its 95% range. Where the ranges overlap, the difference may be chance.")
    order = list(dict.fromkeys(comp["measure"]))
    base = alt.Chart(comp).encode(
        y=alt.Y("measure:N", sort=order, title=None, axis=alt.Axis(labelLimit=380, labelFontSize=13)),
        yOffset=alt.YOffset("group:N", sort=[EJ, REST]),
        color=alt.Color("group:N", scale=GROUP, legend=alt.Legend(title=None, orient="top", labelFontSize=13)),
        tooltip=[alt.Tooltip("measure:N", title="Measure"), alt.Tooltip("group:N", title="Group"),
                 alt.Tooltip("share:Q", title="Share", format=".0%"), alt.Tooltip("low:Q", title="95% range from", format=".0%"),
                 alt.Tooltip("high:Q", title="to", format=".0%"), alt.Tooltip("k:Q", title="Count"), alt.Tooltip("n:Q", title="Out of")])
    rules = base.mark_rule(strokeWidth=2).encode(x=alt.X("low:Q", title=None, axis=alt.Axis(format="%", grid=True, gridColor=GRID, values=[0, 0.25, 0.5, 0.75, 1]),
                                                         scale=alt.Scale(domain=[0, 1])), x2="high:Q")
    points = base.mark_circle(size=110, opacity=1, stroke="white", strokeWidth=2).encode(x="share:Q")
    st.altair_chart((rules + points).properties(height=60 * len(order)), width="stretch")
    with st.expander("Table"):
        t = comp.assign(**{"share": comp["share"].map(pct), "95% range": comp["low"].map(pct) + " to " + comp["high"].map(pct)})
        st.dataframe(t[["measure", "group", "share", "95% range", "k", "n"]].rename(columns={"k": "count", "n": "out of"}),
                     hide_index=True, width="stretch")

    st.subheader("Inspections by pollution burden")
    st.caption("Census tracts in fifths by the EJ Index pollution burden score. The lowest fifth has no EJ tracts. "
               "Inspections are air, water and hazardous waste since 2010.")
    b = by.assign(group=by["ej"].map({True: EJ, False: REST}),
                  fifth=by["burden_q"].map({1: "1 lowest", 2: "2", 3: "3", 4: "4", 5: "5 highest"}))
    charts = []
    for col, title, fmt in [("per_facility", "Inspections per facility", ".2f"), ("per_1k", "Inspections per 1,000 residents", ".2f"),
                            ("share_no_insp", "Residents in a tract with no inspection", ".0%")]:
        charts.append(alt.Chart(b, title=alt.Title(title, fontSize=14, fontWeight="normal", anchor="start")).mark_bar(
            cornerRadiusTopLeft=4, cornerRadiusTopRight=4, stroke="white", strokeWidth=2).encode(
            x=alt.X("fifth:N", title="Burden fifth", axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("group:N", sort=[EJ, REST]),
            y=alt.Y(f"{col}:Q", title=None, axis=alt.Axis(format=fmt[1:] if fmt.endswith("%") else ".1f", gridColor=GRID)),
            color=alt.Color("group:N", scale=GROUP, legend=None),
            tooltip=[alt.Tooltip("fifth:N", title="Burden fifth"), alt.Tooltip("group:N", title="Group"),
                     alt.Tooltip(f"{col}:Q", title=title, format=fmt), alt.Tooltip("tracts:Q", title="Tracts"),
                     alt.Tooltip("residents:Q", title="Residents", format=",")]))
    key = lambda color, label: (f"<span style='display:inline-block;width:12px;height:12px;background:{color};border-radius:2px;"
                                f"margin:0 6px -1px 0'></span>{label}")
    st.markdown(f"<div style='font-size:14px'>{key(BLUE, EJ)}&nbsp;&nbsp;&nbsp;&nbsp;{key(ORANGE, REST)}</div>", unsafe_allow_html=True)
    c = st.columns(3)
    for col, ch in zip(c, charts):
        col.altair_chart(ch, width="stretch", height=300)
    with st.expander("Table"):
        st.dataframe(b[["fifth", "group", "tracts", "residents", "facilities", "inspections", "per_facility", "per_1k", "share_no_insp"]]
                     .rename(columns={"per_facility": "per facility", "per_1k": "per 1,000 residents",
                                      "share_no_insp": "residents with none in tract"}),
                     hide_index=True, width="stretch",
                     column_config={"residents with none in tract": st.column_config.NumberColumn(format="percent")})
    st.markdown("Facilities in EJ neighborhoods are inspected more, and the gap sits in the highest-burden tracts, "
                "where heavy industry is. Inside EJ neighborhoods the inspections cluster in a few industrial tracts: "
                "a larger share of EJ residents live in a tract that had none.")

# --- Sites ---
with tab_sites:
    q = st.text_input("Search a site or community area", placeholder="for example, South Deering")
    match = lambda df: df[df["name"].str.contains(q, case=False, na=False) | df["area"].str.contains(q, case=False, na=False)] if q else df
    money = st.column_config.NumberColumn(format="dollar")
    st.subheader("Sites with the most violation cases since 2010")
    st.dataframe(match(sites).rename(columns={"total": "penalty total", "first": "first case", "last": "last case"}),
                 hide_index=True, width="stretch", height=340,
                 column_config={"penalty total": money, "ej": st.column_config.CheckboxColumn("EJ")})
    st.subheader("Water permits with a violation")
    st.caption("Violation episodes found by December 20, 2025, so each had a full year to get a response.")
    w = water.rename(columns={"FACILITY_NAME": "name", "ptype": "permit type", "never_acted_1y": "never acted on within a year",
                              "formal_ever": "formal action ever"})
    st.dataframe(match(w).drop(columns=["NPDES_ID"]), hide_index=True, width="stretch", height=340,
                 column_config={"ej": st.column_config.CheckboxColumn("EJ")})
    st.subheader("Penalties since 2010")
    st.caption("Sites named: how many sites in the country the action names. Above 1, the amount may cover all of them.")
    st.dataframe(match(pens).rename(columns={"n_sites": "sites named"}), hide_index=True, width="stretch", height=340,
                 column_config={"penalty": money, "ej": st.column_config.CheckboxColumn("EJ")})

# --- About ---
with tab_about:
    st.markdown("""
**Sources.** EPA ECHO downloads (facilities, ICIS-Air, RCRAInfo, NPDES and the effluent file), the City of Chicago's
2023 Environmental Justice Index, 2020 Census tracts and population, and Chicago community areas.

**EJ neighborhood.** The city's rule: a tract in the 75th percentile or higher of the EJ Index, or in the 70th or higher
and sharing a border with a tract in the 75th or higher.

**Cases.** Air: one federally reportable or high priority violation. Hazardous waste: one site and one date a violation
was determined. Water: consecutive quarters over a discharge limit or with a single event such as a spill.

**Follow-through.** An action counts if it came at the same site within a year after the violation. The files do not tie
an action to a specific violation, so this can overstate follow-through at sites with many violations.

**Limits.** Inspections cover facilities active today. Penalties are in dollars of the year they were set. Some facility
locations are mailing addresses. "Never acted on" means no action in public U.S. EPA or Illinois EPA data. Water counts
are small, so the water result is a lead to check, not a conclusion.

**Full findings and code.** Every table, definition and caveat is in
[docs/findings.md](https://github.com/gmedranotorres/vigilancia-chicago/blob/main/docs/findings.md), and the scripts that build them are in the
[repository](https://github.com/gmedranotorres/vigilancia-chicago).
""")

st.divider()
st.caption("Code and full findings on [GitHub](https://github.com/gmedranotorres/vigilancia-chicago) · Data: U.S. EPA ECHO, City of Chicago, U.S. Census Bureau · "
           "Built by Gabriela Medrano T")
