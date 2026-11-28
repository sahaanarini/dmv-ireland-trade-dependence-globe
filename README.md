# Ireland's hidden import dependencies

**Question:** What hidden dependencies exist in Ireland's import network, and which countries play a
disproportionately large role in critical import sectors?

**The visualisation:** a 3D globe you can drag to rotate, with a switch to a flat (2D) map.
For each of eight critical import sectors, arcs run from each supplier to Ireland. Arc width and
circle size show how much Ireland imports. Colour shows the **dependence index**: the supplier's
share of Ireland's sector imports divided by its share of world GDP.

- Warm grey (×1 or less): the supplier sends what its economy's size predicts, or less.
  The US in medicines sits here.
- Amber to deep wine (×3 to ×100): the supplier sends far more than its size predicts.
  Israel in chips (×66), Taiwan in computers (×40). These are the hidden dependencies.

The colour scale gets steadily darker as the index rises, so it still reads when printed in black
and white and for colour-blind readers.

Press **Tour all sectors** and the globe turns from sector to sector. Click a sector on the slider,
hover a circle for exact figures, drag the globe, or press **Flat map** for a 2D view.

## View it
Double-click `viz/ireland_import_dependencies.html`. It works offline.

## Rebuild it
1. Install Python 3.10+ (python.org; on Windows tick "Add Python to PATH").
2. Open a terminal in this folder and run `pip install -r requirements.txt`.
3. Put both source files in `data/`:
   - CSO TSM14, full table as CSV:
     `https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/TSM14/CSV/1.0/en`
   - World Bank GDP (current US$), CSV download:
     `https://data.worldbank.org/indicator/NY.GDP.MKTP.CD`
4. Run:
   ```
   python prepare_data.py
   python build_globe.py
   ```
   (Mac: `python3`, `pip3`.)

## Files
| File | What it does |
|---|---|
| `prepare_data.py` | Cleans both datasets and joins them. Writes `processed/` |
| `build_globe.py` | Builds the globe and embeds everything so it runs offline |
| `processed/cleaning_log.txt` | Every cleaning and integration step, with counts |
| `processed/sector_partner.csv` | Sector x supplier: value, share, GDP share, dependence index |
| `processed/sector_summary.csv` | Per sector: total, concentration (HHI), top-3 share, top supplier |
| `processed/name_matching.csv` | How each CSO country name was matched to a World Bank country |
| `processed/gdp_clean.csv` | One GDP figure per economy, aggregates removed |
| `assets/world_110m.json` | World outline, bundled so the map needs no internet |
| `previews/` | Screenshots for the report |

## Known limits
- Import window is Oct 2025 to Sep 2026 (latest 12 months). GDP is 2024, the last year with
  near-full World Bank coverage.
- Taiwan isn't in World Bank data. Its GDP (US$796bn) is derived from the Central Bank of the
  R.O.C. (Taiwan) Annual Report 2024: current account surplus US$113,834m = 14.3% of GDP.
- Great Britain and Northern Ireland are combined as the UK, because GDP is UK-wide.
- CSO records the country goods were shipped from, which can be a hub (Netherlands, Belgium)
  rather than where they were made.
- A globe only shows one side of the world at a time. The side panel lists the top six suppliers
  so nothing important is hidden.

## Credits
- CSO, TSM14 Value of Merchandise Trade (High-Value Dataset), CC BY 4.0
- World Bank, World Development Indicators, NY.GDP.MKTP.CD, CC BY 4.0
- Central Bank of the Republic of China (Taiwan), Annual Report 2024
- Plotly for Python (MIT); world outline from sane-topojson (Natural Earth, public domain)
- AI declaration: code and analysis developed with help from Claude (Anthropic)
