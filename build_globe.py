"""
Step 2 - Build the 3D interactive globe.

Input : processed/sector_partner.csv, processed/sector_summary.csv  (from prepare_data.py)
Output: viz/ireland_import_dependencies.html  - one self-contained page, works offline

Run   : python build_globe.py
"""
import os
import textwrap

import numpy as np
import pandas as pd
import plotly.graph_objects as go

os.makedirs("viz", exist_ok=True)
sp = pd.read_csv("processed/sector_partner.csv")
summ = pd.read_csv("processed/sector_summary.csv", dtype={"sitc": str})
sp["sitc"] = sp.sitc.astype(str)

# ------------------------------------------------------------------ design tokens
# Checked against the Evergreen & Emery Data Visualization Checklist (2016):
# dark text on white, muted gridlines, no border, one intentional colour scale that
# still reads in black and white and for colour-blind readers.
NAVY, INK, INK2, MUTED = "#14213d", "#1f2328", "#3d4249", "#5c636b"
PAPER, LAND, OCEAN, GRID, BORDER = "#ffffff", "#f7f1e3", "#b9d5e6", "#a3c4d8", "#d9cdb3"
FONT = "system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
SERIF = "Georgia, 'Times New Roman', serif"
IRELAND = (-7.6, 53.2)
GLOBE_LAT = 30  # globe tilt, so Ireland and the tropics are both in view

# Sequential scale on log10(dependence index), x1 ... x100. Lightness falls steadily from
# warm grey to deep wine, so the order survives greyscale printing and colour blindness.
# Suppliers at or below x1 stay a muted slate grey: the colour is kept for the hidden dependencies.
SCALE = [[0.00, "#c3ccd5"], [0.24, "#f6b26b"], [0.50, "#e4572e"], [0.74, "#a4161a"], [1.00, "#4a0d2b"]]


def t_of(index):
    return float(np.clip(np.log10(max(index, 1e-6)) / 2.0, 0, 1))


def colour(index):
    t = t_of(index)
    for (a, ca), (b, cb) in zip(SCALE[:-1], SCALE[1:]):
        if a <= t <= b:
            f = 0 if b == a else (t - a) / (b - a)
            c1 = np.array([int(ca[i:i + 2], 16) for i in (1, 3, 5)])
            c2 = np.array([int(cb[i:i + 2], 16) for i in (1, 3, 5)])
            r, g, bb = (c1 + f * (c2 - c1)).round().astype(int)
            return f"rgb({r},{g},{bb})"
    return SCALE[-1][1]


def fmt_idx(x):
    """Precision readers need: x66, x12, x5.0, x0.4"""
    return f"×{x:.0f}" if x >= 10 else f"×{x:.1f}"


# Supplier map positions (lon, lat): approximate economic centre
POS = {
    "United States": (-90, 38.5), "Germany": (10.4, 51.0), "China": (114, 31), "Italy": (12.5, 43),
    "Switzerland": (8.2, 46.8), "United Kingdom": (-1.8, 52.6), "France": (2.4, 46.7),
    "Canada": (-79.5, 44.5), "Japan": (138.3, 36.2), "Taiwan": (121, 23.7), "Viet Nam": (106.5, 13),
    "Mexico": (-101.5, 22.5), "Poland": (19.4, 52.1), "Malaysia": (101.7, 3.2), "Israel": (34.9, 31.5),
    "Netherlands": (5.3, 52.2), "Belgium": (4.5, 50.6), "Kuwait": (47.6, 29.3), "Azerbaijan": (47.6, 40.3),
    "Norway": (9.5, 61), "Korea, Rep.": (127.8, 36.5), "Czechia": (15.3, 49.8), "Thailand": (100.9, 15),
    "Spain": (-3.7, 40.3), "Sweden": (15.5, 60), "India": (78.9, 21), "Singapore": (103.8, 1.35),
    "Denmark": (9.5, 56), "Austria": (14.5, 47.6), "Turkiye": (33, 39), "Hungary": (19.3, 47.2),
    "Philippines": (122, 12.5), "Indonesia": (113, -1), "Brazil": (-47, -20), "Saudi Arabia": (45, 24),
    "Norway ": (9.5, 61), "Ireland": IRELAND, "Portugal": (-8.2, 39.6), "Slovak Republic": (19.7, 48.7),
    "Romania": (25, 46), "Finland": (26, 62), "Australia": (145, -33), "Nigeria": (8, 9.5),
    "Russian Federation": (37.6, 55.7), "Hong Kong SAR, China": (114.2, 22.3), "Costa Rica": (-84, 10),
    "Puerto Rico": (-66.5, 18.2), "Lithuania": (23.9, 55.2), "Algeria": (3, 28), "Egypt, Arab Rep.": (30.8, 26.8), "United Arab Emirates": (54.4, 24.4),
}
SHORT = {"Viet Nam": "Vietnam", "United States": "US", "United Kingdom": "UK", "Korea, Rep.": "South Korea",
         "Slovak Republic": "Slovakia", "Hong Kong SAR, China": "Hong Kong"}
name = lambda s: SHORT.get(s, s)

# Fixed label directions for neighbours that would collide in Europe; others point inward
LABEL_POS = {"United Kingdom": "top left", "Netherlands": "top right", "Belgium": "bottom right",
             "France": "bottom left", "Germany": "top right", "Switzerland": "bottom right",
             "Italy": "bottom right", "Czechia": "bottom right", "Poland": "top right",
             "Israel": "middle right", "China": "top center", "Taiwan": "top left",
             "Thailand": "bottom left", "Viet Nam": "bottom left"}


def label_pos(supplier, centre_lon):
    if supplier in LABEL_POS:
        return LABEL_POS[supplier]
    d = (POS[supplier][0] - centre_lon + 540) % 360 - 180
    return "top left" if d > 25 else "top right" if d < -25 else "top center"


N_SHOW = 8      # suppliers drawn per sector
N_LABEL = 3     # suppliers labelled on the globe

ORDER = ["54", "79", "75", "77", "76", "51", "33", "78"]  # by import value, largest first
SLIDER_LABEL = {"Medicines & pharmaceuticals": "Medicines", "Aircraft & other transport equipment": "Aircraft",
                "Computers & office machines": "Computers", "Electrical machinery & chips": "Chips",
                "Telecoms & phones": "Telecoms", "Organic chemicals": "Chemicals",
                "Petroleum & fuels": "Fuels", "Road vehicles": "Vehicles"}
# Key points shown as bullets in the side panel (one list item per point)
CAPTIONS = {
    "54": ["The US supplies a quarter of Ireland's medicines, in line with its share of world GDP (×1.0).",
           "Germany (×5.0) and Switzerland (×7.8) supply more than their economic size would suggest."],
    "79": ["France supplies 35%, twelve times its share of world GDP.",
           "France and the US together account for 64% of the sector."],
    "75": ["Taiwan supplies 28% of Ireland's computers, forty times its share of world GDP.",
           "With Vietnam (×29) and Malaysia (×17), three economies account for 46%."],
    "77": ["Israel supplies 32%, about 66 times its share of world GDP.",
           "This is the most concentrated dependency in the data.",
           "The next highest index in the sector is Taiwan's, at ×10."],
    "76": ["Taiwan, Thailand, Vietnam and Czechia each supply about 30 times their share of world GDP.",
           "Together they account for 60% of telecoms and phone imports."],
    "51": ["China supplies 36% of organic chemicals, an input to pharmaceutical manufacturing.",
           "Switzerland (×16) and Norway (×12) supply far more than their economic size would suggest."],
    "33": ["The US, UK and Netherlands supply 72% of Ireland's fuel.",
           "The Netherlands, a refining and shipping hub, reaches ×19.",
           "Azerbaijan reaches ×66 on a 4% share."],
    "78": ["This is the least concentrated sector: no supplier exceeds 21%.",
           "Czechia stands out at ×18 on a 5% share."],
}


def bullets(points, width=46):
    """Bullet list for a plotly annotation, with wrapped lines indented under the text."""
    out = []
    for pt in points:
        lines = textwrap.wrap(pt, width)
        out.append("•&nbsp;&nbsp;" + lines[0])
        out += ["&nbsp;&nbsp;&nbsp;&nbsp;" + ln for ln in lines[1:]]
    return "<br>".join(out)


def centre_for(sitc):
    """Rotate the globe so Ireland and the top suppliers (by value) are both in view."""
    top = sp[sp.sitc == sitc].head(3)
    lons = [POS[s][0] for s in top.supplier if s in POS] + [IRELAND[0]]
    lats = [POS[s][1] for s in top.supplier if s in POS] + [IRELAND[1]]
    w = list(top.value_m[top.supplier.isin(POS)]) + [top.value_m.sum()]
    # average on the unit circle so -170 and +170 average to 180, not 0
    ang = np.radians(lons)
    lon = np.degrees(np.arctan2(np.average(np.sin(ang), weights=w), np.average(np.cos(ang), weights=w)))
    lat = float(np.clip(np.average(lats, weights=w), 20, 45))
    return float(lon), lat


VMAX = sp[sp["rank"] <= N_SHOW].value_m.max()
SIZEREF = 2.0 * VMAX / (46 ** 2)


def sector_traces(sitc):
    s = sp[(sp.sitc == sitc) & (sp["rank"] <= N_SHOW) & sp.supplier.isin(POS)].copy()
    s = s.sort_values("value_m")  # big ones drawn last, on top
    # Supplier countries are tinted with their dependence colour, so the map itself shows
    # where each sector comes from. Every other country stays neutral sand.
    fills = go.Choropleth(locations=s.iso3, z=[t_of(x) for x in s.dependence_index], locationmode="ISO-3",
                          colorscale=SCALE, zmin=0, zmax=1, showscale=False, hoverinfo="skip",
                          marker=dict(opacity=0.85, line=dict(width=0.6, color="#ffffff")))
    arcs = [go.Scattergeo(lon=[POS[r.supplier][0], IRELAND[0]], lat=[POS[r.supplier][1], IRELAND[1]],
                          mode="lines", hoverinfo="skip", showlegend=False, opacity=0.82,
                          line=dict(width=float(1 + 13 * np.sqrt(r.value_m / VMAX)),
                                    color=colour(r.dependence_index)))
            for r in s.itertuples()]
    arcs += [go.Scattergeo(lon=[None], lat=[None], mode="lines", showlegend=False, hoverinfo="skip")
             for _ in range(N_SHOW - len(arcs))]  # keep trace count fixed across frames
    hover = [f"<b>{name(r.supplier)}</b> · {r.sector}<br>"
             f"Imports to Ireland: €{r.value_m / 1000:.2f}bn ({r.share:.0%} of the sector)<br>"
             f"Share of world GDP: {r.gdp_share:.2%}<br>"
             f"<b>Dependence: {fmt_idx(r.dependence_index)}</b> "
             f"({'more' if r.dependence_index >= 1 else 'less'} than its economic size predicts)"
             for r in s.itertuples()]
    lab = [f"{name(r.supplier)} {r.share:.0%}" if r.rank <= N_LABEL else "" for r in s.itertuples()]
    bubbles = go.Scattergeo(
        lon=[POS[r][0] for r in s.supplier], lat=[POS[r][1] for r in s.supplier],
        mode="markers+text", text=lab,
        textposition=[label_pos(x, centre_for(sitc)[0]) for x in s.supplier],
        textfont=dict(family=FONT, size=14, color=INK),
        hovertext=hover, hoverinfo="text", showlegend=False,
        marker=dict(size=s.value_m.values, sizemode="area", sizeref=SIZEREF, sizemin=4,
                    color=[t_of(x) for x in s.dependence_index], colorscale=SCALE, cmin=0, cmax=1,
                    line=dict(width=1.5, color="#ffffff"),
                    colorbar=dict(orientation="h", x=0.30, y=0.03, len=0.42, thickness=12,
                                  xanchor="center", yanchor="bottom", outlinewidth=0,
                                  tickvals=[t_of(v) for v in (1, 3, 10, 30, 100)],
                                  ticktext=["×1 or less", "×3", "×10", "×30", "×100"],
                                  tickfont=dict(family=FONT, size=13, color=INK2),
                                  title=dict(text="<b>Dependence index</b>: share of Ireland's sector imports ÷ share of world GDP",
                                             side="top", font=dict(family=FONT, size=13, color=INK)))))
    return [fills] + arcs + [bubbles, supplier_table(sitc)]


def supplier_table(sitc):
    s = sp[sp.sitc == sitc].head(6)
    rows_fill = [["#ffffff", "#f6f1e7"][i % 2] for i in range(len(s))]
    return go.Table(
        domain=dict(x=[0.64, 0.97], y=[0.04, 0.44]),
        columnwidth=[0.4, 2.2, 1.2, 1.2],
        header=dict(values=["<b>#</b>", "<b>Top supplier</b>", "<b>Share</b>", "<b>Imports</b>"],
                    align=["center", "left", "right", "right"], height=32,
                    fill_color="#14213d", line_color="#14213d",
                    font=dict(family=FONT, size=13.5, color="#ffffff")),
        cells=dict(values=[list(range(1, len(s) + 1)),
                           [name(x) for x in s.supplier],
                           [f"{x:.0%}" for x in s.share],
                           [f"€{v / 1000:.1f}bn" if v >= 1000 else f"€{v:,.0f}m" for v in s.value_m]],
                   align=["center", "left", "right", "right"], height=29,
                   fill_color=[rows_fill], line_color="#e4dccb",
                   font=dict(family=FONT, size=14.5, color=[[INK] * len(s), [INK] * len(s),
                                                            [NAVY] * len(s), [INK2] * len(s)])))


def panel(sitc):
    r = summ[summ.sitc == sitc].iloc[0]
    s = sp[sp.sitc == sitc].head(6)
    X = 0.64
    return [
        dict(x=X, y=0.90, xref="paper", yref="paper", xanchor="left", yanchor="top", showarrow=False,
             text=f"SECTOR {ORDER.index(sitc) + 1} OF {len(ORDER)}",
             font=dict(family=FONT, size=12.5, color=NAVY)),
        dict(x=X, y=0.865, xref="paper", yref="paper", xanchor="left", yanchor="top", showarrow=False,
             text=f"<b>{r.sector}</b>", font=dict(family=SERIF, size=25, color=NAVY)),
        dict(x=X, y=0.80, xref="paper", yref="paper", xanchor="left", yanchor="top", showarrow=False,
             align="left", font=dict(family=FONT, size=15, color=INK2),
             text=f"€{r.imports_m / 1000:.1f}bn imported in 12 months<br>"
                  f"Top 3 suppliers = <b>{r.top3_share:.0%}</b>"),
        dict(x=X, y=0.705, xref="paper", yref="paper", xanchor="left", yanchor="top", showarrow=False,
             align="left", font=dict(family=FONT, size=15, color=INK),
             text=bullets(CAPTIONS[sitc])),
    ]


STATIC = [
    dict(x=0.0, y=-0.035, xref="paper", yref="paper", xanchor="left", yanchor="top", showarrow=False,
         align="left", font=dict(family=FONT, size=12, color=MUTED),
         text=("Arc width and circle area show import value. ×1 means a supplier's share of Ireland's "
               "imports equals its share of world GDP. Drag the globe to rotate it.<br>"
               "Sources: CSO TSM14 Value of Merchandise Trade (High-Value Dataset), imports Oct 2025 to Sep 2026; "
               "World Bank GDP (current US$), 2024;<br>Taiwan GDP derived from the Central Bank of the "
               "Republic of China (Taiwan) Annual Report 2024.")),
]

# ------------------------------------------------------------------ frames: hold + spin
SPIN = 14
frames, durations, step_names = [], [], []
prev_c = centre_for(ORDER[-1])
for sitc in ORDER:
    c = centre_for(sitc)
    dlon = (c[0] - prev_c[0] + 540) % 360 - 180  # shortest way round
    data = sector_traces(sitc)
    ann = panel(sitc) + STATIC
    for k in range(1, SPIN + 1):
        f = 0.5 - 0.5 * np.cos(np.pi * k / SPIN)  # ease in-out
        rot = dict(lon=prev_c[0] + f * dlon)
        last = k == SPIN
        nm = summ.loc[summ.sitc == sitc, "sector"].iloc[0] if last else f"{sitc}-spin{k}"
        frames.append(go.Frame(name=nm, data=data, traces=list(range(1, N_SHOW + 4)),
                               layout=dict(geo=dict(projection=dict(rotation=rot)), annotations=ann)))
        durations.append(4200 if last else 45)
        if last:
            step_names.append((nm, rot))
    prev_c = c

first = ORDER[0]
c0 = centre_for(first)
ireland = go.Scattergeo(lon=[IRELAND[0]], lat=[IRELAND[1]], mode="markers+text", text=["<b>Ireland</b>"],
                        textposition="middle left", hoverinfo="skip", showlegend=False,
                        textfont=dict(family=FONT, size=14, color=NAVY),
                        marker=dict(size=12, color=NAVY, line=dict(width=2, color="#ffffff")))
ireland_fill = go.Choropleth(locations=["IRL"], z=[1], locationmode="ISO-3", showscale=False,
                             colorscale=[[0, NAVY], [1, NAVY]], hoverinfo="skip",
                             marker=dict(line=dict(width=0.6, color="#ffffff")))
fig = go.Figure(data=[ireland_fill] + sector_traces(first) + [ireland], frames=frames)

play_args = [None, dict(frame=[dict(duration=d, redraw=True) for d in durations],
                        transition=dict(duration=0), fromcurrent=True, mode="immediate")]
fig.update_layout(
    # Plotly never wraps a title, so long titles are split into lines by hand
    title=dict(text=("<b>Ireland's Hidden Import Dependencies</b>"
                     "<br><span style='font-size:19px'>Uncovering the countries that power critical supply chains</span>"
                     "<br><span style='font-size:15px;color:#3d4249'>Eight critical import sectors, "
                     "October 2025 to September 2026. Darker colour means a supplier sends far more than "
                     "its share of world GDP would predict.</span>"),
               x=0.012, xanchor="left", y=0.975, yanchor="top", font=dict(family=SERIF, size=27, color=NAVY)),
    annotations=panel(first) + STATIC,
    dragmode="pan",  # drag rotates the globe (a table trace otherwise switches this to zoom)
    paper_bgcolor=PAPER, plot_bgcolor=PAPER, font=dict(family=FONT, color=INK),
    autosize=True,  # fill the browser window (size set by the page, see write_html below)
    margin=dict(l=20, r=30, t=128, b=145),
    hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c9cdd2", font=dict(family=FONT, size=13, color=INK)),
    geo=dict(projection=dict(type="orthographic", rotation=dict(lon=c0[0], lat=GLOBE_LAT, roll=0), scale=1.0),
             domain=dict(x=[0.0, 0.60], y=[0.10, 1.0]),
             showland=True, landcolor=LAND, showocean=True, oceancolor=OCEAN, showcountries=True,
             countrycolor=BORDER, countrywidth=0.6, showcoastlines=False, showframe=False,
             showlakes=False, bgcolor=PAPER,
             lonaxis=dict(showgrid=True, gridcolor=GRID, gridwidth=0.5, dtick=30),
             lataxis=dict(showgrid=True, gridcolor=GRID, gridwidth=0.5, dtick=30)),
    updatemenus=[dict(type="buttons", direction="left", x=0.0, y=-0.135, xanchor="left", yanchor="top",
                      showactive=False, bgcolor="#ffffff", bordercolor="#c9cdd2",
                      font=dict(family=FONT, size=13, color=NAVY), pad=dict(r=10),
                      buttons=[dict(label="▶ Tour all sectors", method="animate", args=play_args),
                               dict(label="❚❚ Pause", method="animate",
                                    args=[[None], dict(frame=dict(duration=0, redraw=False),
                                                       mode="immediate", transition=dict(duration=0))])]),
                 dict(type="buttons", direction="left", x=0.0, y=0.885, xanchor="left", yanchor="top",
                      showactive=True, active=0, bgcolor="#ffffff", bordercolor="#c9cdd2",
                      font=dict(family=FONT, size=13, color=NAVY), pad=dict(r=6),
                      buttons=[dict(label="Globe", method="relayout",
                                    args=[{"geo.projection.type": "orthographic",
                                           "geo.projection.rotation.lat": GLOBE_LAT}]),
                               dict(label="Flat map", method="relayout",
                                    args=[{"geo.projection.type": "natural earth",
                                           "geo.projection.rotation.lat": 0}])])],
    sliders=[dict(active=0, x=0.25, y=-0.12, len=0.72, xanchor="left", yanchor="top", pad=dict(t=0),
                  currentvalue=dict(visible=False),
                  bgcolor="#ffffff", bordercolor="#c9cdd2", activebgcolor=NAVY, tickcolor="#c9cdd2",
                  font=dict(family=FONT, size=12.5, color=INK2),
                  steps=[dict(method="animate", label=SLIDER_LABEL.get(nm, nm),
                              args=[[nm], dict(mode="immediate", frame=dict(duration=0, redraw=True),
                                               transition=dict(duration=0))])
                         for nm, _ in step_names])],
)

out = "viz/ireland_import_dependencies.html"
fig.write_html(out, include_plotlyjs=True, full_html=True, auto_play=False,
               default_width="100%", default_height="100vh",
               config=dict(displaylogo=False, scrollZoom=False, responsive=True,
                           modeBarButtonsToRemove=["select2d", "lasso2d"]))

# Offline: embed the world outline instead of letting plotly fetch it from cdn.plot.ly
with open("assets/world_110m.json", encoding="utf-8") as f:
    topo = f.read()
with open(out, encoding="utf-8") as f:
    html = f.read()
# The chart fills the window; below a minimum size the page scrolls instead of squashing the panel.
PAGE_CSS = ("<style>html,body{margin:0;padding:0;background:#ffffff}"
            ".plotly-graph-div{min-width:1150px;min-height:820px}</style>")
html = html.replace("<head>", "<head><meta charset='utf-8'><title>Ireland's hidden import dependencies</title>" + PAGE_CSS +
                    "<script>window.PlotlyGeoAssets={topojson:{world_110m:" + topo + "}};</script>", 1)
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
missing = sorted(set(sp[sp["rank"] <= N_SHOW].supplier) - set(POS))
print(f"Wrote {out} ({os.path.getsize(out) / 1e6:.1f} MB), {len(frames)} frames."
      f"{' No position for: ' + str(missing) if missing else ''}")
