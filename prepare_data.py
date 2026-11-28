"""
Step 1 - Clean CSO trade data + World Bank GDP data and integrate them.

Inputs (put in data/):
  TSM14*.csv                       CSO TSM14 Value of Merchandise Trade (High-Value Dataset)
  API_NY.GDP.MKTP.CD_DS2_*.csv     World Bank GDP (current US$), World Development Indicators

Outputs (processed/):
  sector_partner.csv    critical sector x supplier country: import value, share, GDP share, dependence index
  sector_summary.csv    one row per critical sector: total, concentration (HHI), top supplier
  gdp_clean.csv         one GDP value per country (2024, US$)
  name_matching.csv     every CSO country and the World Bank country it was matched to
  cleaning_log.txt      every step with counts - use for report section 2

Run: python prepare_data.py
"""
import glob
import os

import numpy as np
import pandas as pd

os.makedirs("processed", exist_ok=True)
LOG = []


def log(msg=""):
    print(msg)
    LOG.append(msg)


# =========================================================== 1. CSO TSM14 imports
def find(pattern, what):
    hits = sorted(glob.glob(os.path.join("data", pattern)))
    if not hits:
        print(f"\nERROR: no {what} found in the data folder.")
        print(f"  Looked for a file named like: data/{pattern}")
        print(f"  Files in data/ right now: {os.listdir('data') if os.path.isdir('data') else 'NO data FOLDER'}")
        print("  See README step 3.")
        raise SystemExit(1)
    return hits[-1]


if not os.path.isfile("prepare_data.py"):
    raise SystemExit("ERROR: run this from inside the ireland-import-dependencies folder.")
path = find("TSM14*.csv", "CSO trade file (TSM14)")
t = pd.read_csv(path, encoding="utf-8-sig")  # utf-8-sig strips the byte-order mark in the header
log(f"[CSO] Loaded {os.path.basename(path)}: {len(t):,} rows")
t = t.rename(columns={"Statistic Label": "flow", "Month": "month_text", "Commodity group": "commodity",
                      "Countries and Territories": "country", "VALUE": "value_k"})
t["month"] = pd.to_datetime(t.month_text, format="%Y %B")
log(f"[CSO] Month text ('2025 August') parsed to dates: {t.month.min():%b %Y} - {t.month.max():%b %Y}")

t = t[t.flow == "Value of Imports"].copy()
log(f"[CSO] Kept imports only: {len(t):,} rows")

# Latest 12 complete months, so every season counts once
end = t.month.max()
start = end - pd.DateOffset(months=11)
t = t[t.month.between(start, end)]
log(f"[CSO] Window = latest 12 months, {start:%b %Y} - {end:%b %Y}: {len(t):,} rows")

blank = t.value_k.isna().sum()
log(f"[CSO] Blank values (no recorded trade): {blank:,} ({blank / len(t):.1%}) -> treated as 0")
t["value_k"] = t.value_k.fillna(0)

t["country"] = t.country.replace({"Virign Islands, United States": "Virgin Islands, United States"})
log("[CSO] Fixed source typo 'Virign Islands, United States'")

pseudo = t.country.str.contains(r"^Stores and Provisions|^Unknown")
log(f"[CSO] Pseudo-countries (ship stores, unknown partner) removed: "
    f"{t.loc[pseudo, 'value_k'].sum() / t.value_k.sum():.1%} of import value")
t = t[~pseudo]

t["sitc"] = t.commodity.str.extract(r"\((\d+)\)\s*$")[0]
t["value_m"] = t.value_k / 1000  # EUR thousand -> EUR million
total_imports = t.value_m.sum()
log(f"[CSO] Total imports in window: EUR {total_imports / 1000:.1f}bn")

# Critical sectors: the largest import groups plus energy (security of supply)
SECTORS = {
    "54": "Medicines & pharmaceuticals",
    "79": "Aircraft & other transport equipment",
    "75": "Computers & office machines",
    "77": "Electrical machinery & chips",
    "78": "Road vehicles",
    "51": "Organic chemicals",
    "33": "Petroleum & fuels",
    "76": "Telecoms & phones",
}
t = t[t.sitc.isin(SECTORS)]
t["sector"] = t.sitc.map(SECTORS)
log(f"[CSO] {len(SECTORS)} critical sectors (SITC {', '.join(SECTORS)}) = "
    f"{t.value_m.sum() / total_imports:.0%} of all imports")

# =========================================================== 2. World Bank GDP
gpath = find("API_NY.GDP.MKTP.CD*.csv", "World Bank GDP file")
g = pd.read_csv(gpath, skiprows=4)  # 4 lines of metadata above the header
g = g.drop(columns=[c for c in g.columns if c.startswith("Unnamed")])
log(f"\n[WB] Loaded {os.path.basename(gpath)}: {len(g)} rows, years "
    f"{[c for c in g.columns if c.isdigit()][0]}-{[c for c in g.columns if c.isdigit()][-1]}")

# Rows that are regions / income groups, not countries (World Bank aggregate codes)
AGGREGATES = set("""AFE AFW ARB CEB CSS EAP EAR EAS ECA ECS EMU EUU FCS HIC HPC IBD IBT IDA IDB IDX
INX LAC LCN LDC LIC LMC LMY LTE MEA MIC MNA NAC OED OSS PRE PSS PST SAS SSA SSF SST TEA TEC TLA
TMN TSA TSS UMC WLD""".split())
n0 = len(g)
g = g[~g["Country Code"].isin(AGGREGATES)]
log(f"[WB] Removed {n0 - len(g)} aggregate rows (World, EU, income groups, regions...) -> {len(g)} economies")

YEAR = "2024"
cov = {y: int(g[y].notna().sum()) for y in ["2023", "2024", "2025"]}
log(f"[WB] Countries with GDP: {cov}. Using {YEAR}: the latest year with near-full coverage")
gdp = g[["Country Name", "Country Code", YEAR]].rename(
    columns={"Country Name": "wb_name", "Country Code": "iso3", YEAR: "gdp_usd"})
missing_latest = gdp.gdp_usd.isna()
gdp.loc[missing_latest, "gdp_usd"] = g.loc[missing_latest, "2023"]
log(f"[WB] {missing_latest.sum()} economies missing {YEAR} -> filled with 2023 where available; "
    f"{gdp.gdp_usd.isna().sum()} still blank (excluded from the index)")

# Taiwan is not in World Bank data. Derived from Central Bank of the Republic of China (Taiwan)
# Annual Report 2024: current account surplus US$113,834m = 14.3% of nominal GDP.
TAIWAN_GDP = 113_834e6 / 0.143
gdp = pd.concat([gdp, pd.DataFrame([{"wb_name": "Taiwan", "iso3": "TWN", "gdp_usd": TAIWAN_GDP}])])
log(f"[WB] Taiwan absent from World Bank -> added from Taiwan central bank figures: "
    f"US${TAIWAN_GDP / 1e9:.0f}bn")
gdp = gdp.dropna(subset=["gdp_usd"])
world_gdp = gdp.gdp_usd.sum()
gdp["gdp_share"] = gdp.gdp_usd / world_gdp
log(f"[WB] World GDP (sum of economies): US${world_gdp / 1e12:.1f} trillion")
gdp.to_csv("processed/gdp_clean.csv", index=False)

# =========================================================== 3. integrate: match names
NAME_MAP = {
    "USA": "United States", "Great Britain": "United Kingdom", "Northern Ireland": "United Kingdom",
    "South Korea": "Korea, Rep.", "Slovakia": "Slovak Republic", "Egypt": "Egypt, Arab Rep.",
    "Hong Kong": "Hong Kong SAR, China", "Russia": "Russian Federation", "Moldova, Republic of": "Moldova",
    "Bahamas": "Bahamas, The", "Lao People's Democratic Republic": "Lao PDR",
    "Iran, Islamic Republic of": "Iran, Islamic Rep.", "Macao": "Macao SAR, China",
    "Congo (the)": "Congo, Rep.", "Bolivia, (Plurinational State of)": "Bolivia",
    "Venezuela, Bolivarian republic of": "Venezuela, RB", "Tanzania, United Republic of": "Tanzania",
    "Occupied Palestinian Territory": "West Bank and Gaza",
    "Congo,(Democratic Republic of Rep)": "Congo, Dem. Rep.",
    "Micronesia, Federated States of": "Micronesia, Fed. Sts.", "Gambia": "Gambia, The",
    "Kyrgyzstan": "Kyrgyz Republic", "St Kitt and Nevis": "St. Kitts and Nevis",
    "Virgin Islands, United States": "Virgin Islands (U.S.)", "Cape Verde": "Cabo Verde",
    "St Lucia": "St. Lucia", "St Vincent and the Grenadines": "St. Vincent and the Grenadines",
    "Virgin Islands, British": "British Virgin Islands", "Yemen": "Yemen, Rep.",
    "Turkey": "Turkiye", "Czech Republic": "Czechia", "Viet Nam": "Viet Nam",
}
names = pd.DataFrame({"cso_name": sorted(t.country.unique())})
names["wb_name"] = names.cso_name.map(NAME_MAP).fillna(names.cso_name)
names = names.merge(gdp[["wb_name", "iso3"]], on="wb_name", how="left")
exact = names.cso_name.isin(gdp.wb_name).sum()
mapped = names.cso_name.isin(NAME_MAP).sum()
names.to_csv("processed/name_matching.csv", index=False)
t = t.merge(names, left_on="country", right_on="cso_name", how="left")
unmatched_val = t.loc[t.iso3.isna(), "value_m"].sum()
log(f"\n[JOIN] {len(names)} CSO partner names: {exact} match World Bank names exactly, "
    f"{mapped} fixed by a mapping table (e.g. USA, Great Britain, South Korea)")
log(f"[JOIN] Still unmatched (tiny territories with no GDP): {names.iso3.isna().sum()} names, "
    f"{unmatched_val / t.value_m.sum():.3%} of critical-sector imports -> kept in totals, no index")
log("[JOIN] Great Britain + Northern Ireland both map to the UK: combined, because GDP is UK-wide")

# =========================================================== 4. metrics
# Combine GB + NI into one supplier, keep a display name
t["supplier"] = t.wb_name.replace({"United Kingdom": "United Kingdom"})
sp = (t.groupby(["sitc", "sector", "supplier", "iso3"], dropna=False).value_m.sum().reset_index())
sp = sp[sp.value_m > 0]
sector_tot = sp.groupby("sitc").value_m.transform("sum")
sp["share"] = sp.value_m / sector_tot
sp = sp.merge(gdp[["iso3", "gdp_share"]], on="iso3", how="left")
# Dependence index: share of Ireland's sector imports / share of world GDP.
# 1 = what the supplier's economic size alone would predict; 30 = thirty times more.
sp["dependence_index"] = sp.share / sp.gdp_share
sp["rank"] = sp.groupby("sitc").value_m.rank(ascending=False, method="first").astype(int)
sp = sp.sort_values(["sitc", "rank"])
sp.round(6).to_csv("processed/sector_partner.csv", index=False)

summ = (sp.groupby(["sitc", "sector"])
          .apply(lambda s: pd.Series({
              "imports_m": s.value_m.sum(),
              "hhi": (s.share ** 2).sum(),
              "top3_share": s.nlargest(3, "value_m").share.sum(),
              "top_supplier": s.loc[s.value_m.idxmax(), "supplier"],
              "top_share": s.share.max(),
              "n_suppliers": int((s.value_m > 0).sum())}), include_groups=False)
          .reset_index().sort_values("imports_m", ascending=False))
summ.round(4).to_csv("processed/sector_summary.csv", index=False)

log("\n[RESULT] Critical sectors, latest 12 months:")
for _, r in summ.iterrows():
    top = sp[(sp.sitc == r.sitc)].head(3)
    tops = "; ".join(f"{x.supplier} {x.share:.0%} (x{x.dependence_index:.1f})" for x in top.itertuples())
    log(f"  {r.sector:38s} EUR {r.imports_m / 1000:5.1f}bn  HHI {r.hhi:.2f}  | {tops}")

with open("processed/cleaning_log.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
