# Cumplimiento

**When an environmental violation is found at a Chicago facility, what happens next, and does it depend on the neighborhood?**

Cumplimiento ("compliance" in Spanish) follows EPA and Illinois EPA enforcement records for Chicago's air and hazardous waste facilities. It compares the city's environmental justice (EJ) neighborhoods with the rest of the city on two things: who gets inspected, and whether violations lead to formal action and a return to compliance.

Work in progress. The data pipeline and first comparison are done. The interactive app is next.

## First results

Records from 2010 to December 2026. 95% ranges in brackets.

| | EJ neighborhoods | Rest of the city |
|---|---|---|
| Census tracts | 233 (29%) | 559 |
| Active air, water and hazardous waste facilities | 1,355 | 2,667 |
| Facilities inspected at least once since 2010 | 21% [19–23%] | 10% [9–11%] |
| Inspections per facility since 2010 | 0.96 | 0.30 |
| Air violations with formal action within a year | 60% [51–67%] | 57% [48–65%] |
| Air violations back in compliance | 90% | 88% |

Facilities in EJ neighborhoods are inspected about twice as often, also when larger facilities are compared only with larger ones and smaller with smaller. What follows an air violation is about the same in both groups. Hazardous waste violations are too few (93 since 2010) to compare. Inspections follow where regulated industry is: the highest-burden fifth of tracts got 73% of all inspections, and the EJ gap sits there, not in middle-burden tracts. Tracts with bad air from traffic and diesel but few permitted sites get little attention. The high-burden tracts with no inspection are mostly small, everyday sites (pharmacies, gas stations, auto shops, schools, office towers), with a few metal recyclers and large waste generators worth a closer look. Details, definitions and caveats: [docs/findings.md](docs/findings.md).

## Data

| Source | What it gives |
|---|---|
| [EPA ECHO Exporter](https://echo.epa.gov/tools/data-downloads) | Every regulated facility: location, programs, 5-year inspection and enforcement summary |
| [ECHO ICIS-Air download](https://echo.epa.gov/tools/data-downloads/icis-air-download-summary) | Clean Air Act violations, inspections, formal and informal actions |
| [ECHO RCRAInfo download](https://echo.epa.gov/tools/data-downloads/rcrainfo-download-summary) | Hazardous waste violations, inspections and enforcement |
| [Chicago EJ Index, 2023](https://www.chicago.gov/city/en/depts/env/supp_info/cumulative-impact-assessment.html) | Score for each census tract, from the city's Cumulative Impact Assessment |
| [Census TIGER/Line 2020 tracts](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html) | Tract boundaries |
| [Chicago community areas](https://data.cityofchicago.org/d/igwz-8jzy) | City limits and neighborhood names |

An **EJ neighborhood** follows the city's rule: a tract whose EJ Index score is in the 75th percentile or higher, or in the 70th or higher and sharing a border with a tract in the 75th or higher.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and about 3.5 GB of disk space.

```bash
uv sync
uv run python scripts/01_download.py      # public data into data/raw
uv run python scripts/02_profile_chicago.py
uv run python scripts/03_count_cases.py
uv run python scripts/04_ej_compare.py
uv run python scripts/05_burden.py
uv run python scripts/06_gap_sites.py
```

The city's site blocks scripted downloads of the EJ Index workbook. `01_download.py` prints the page to open and where to save the file.

| Script | What it does |
|---|---|
| `01_download.py` | Downloads ECHO, Census and city files, skipping any already there |
| `02_profile_chicago.py` | Places facilities inside Chicago and checks how complete their records are |
| `03_count_cases.py` | Builds violation cases since 2010 and what followed each one |
| `04_ej_compare.py` | Tags EJ tracts and compares inspections and follow-through |
| `05_burden.py` | Compares inspections with each tract's pollution burden score |
| `06_gap_sites.py` | Profiles the sites in high-burden tracts with no inspection |

Outputs go to `data/out`.

## Next

- Inspections per resident, with Census population counts
- Repeat violators and penalties
- Water permits and inspections (Clean Water Act)
- A Streamlit app with a map and the comparison

## License

MIT
