# Vigilancia

**When an environmental violation is found at a Chicago facility, what happens next, and does it depend on the neighborhood?**

Vigilancia ("oversight" in Spanish) follows U.S. EPA and Illinois EPA enforcement records for Chicago's air, water and hazardous waste facilities. It compares the city's environmental justice (EJ) neighborhoods with the rest of the city on who gets inspected, whether violations lead to formal action and penalties, and which sites keep violating.

The analysis is done. **Explore it in the live map app: [vigilancia-chicago.streamlit.app](https://vigilancia-chicago.streamlit.app)**

## First results

Records from 2010 to December 2026. 95% ranges in brackets.

| | EJ neighborhoods | Rest of the city |
|---|---|---|
| Census tracts | 233 (29%) | 559 |
| Active air, water and hazardous waste facilities | 1,355 | 2,667 |
| Facilities inspected at least once since 2010 (air, water or waste) | 22% [20–24%] | 12% [10–13%] |
| Air and waste inspections per facility since 2010 | 0.96 | 0.30 |
| Inspections per 1,000 residents since 2010 (air, water, waste) | 1.85 | 0.45 |
| Residents in a tract with no inspection since 2010 | 60% | 72% |
| Air violations with formal action within a year | 60% [51–67%] | 57% [48–65%] |
| Air violations back in compliance | 90% | 88% |
| Violating sites with 2 or more cases since 2010 | 39% [31–48%] | 38% [30–46%] |
| Violating sites that paid a penalty since 2010 | 35% [27–44%] | 20% [14–28%] |
| Water permits inspected since 2010 | 30% [23–38%] | 28% [22–35%] |
| Water permits with a violation never acted on within a year | 62% [36–82%] (8 of 13) | 5% [1–22%] (1 of 22) |

Facilities in EJ neighborhoods are inspected about twice as often, also when larger facilities are compared only with larger ones and smaller with smaller. What follows an air violation is about the same in both groups. Sites violate again about as often in both, but violators in EJ neighborhoods are more likely to pay a penalty (35% against 20%), and pay more, mostly through U.S. EPA. Hazardous waste violations are too few (93 since 2010) to compare. Inspections follow where regulated industry is: the highest-burden fifth of tracts got 73% of all inspections, and the EJ gap sits there, not in middle-burden tracts. Tracts with bad air from traffic and diesel but few permitted sites get little attention: 55% of residents in the highest-exposure fifth live in a tract with no inspection since 2010. Per resident, EJ neighborhoods get four times the inspections, but these cluster in a few industrial tracts, and 60% of EJ residents live in a tract that had none. The high-burden tracts with no inspection are mostly small, everyday sites (pharmacies, gas stations, auto shops, schools, office towers), with a few metal recyclers and large waste generators worth a closer look.

**Water is the exception.** Water permits are inspected about equally, but of 13 permits in EJ neighborhoods with a water violation, 8 never had a recorded response within a year, against 1 of 22 elsewhere. Seven of the eight are industrial sites along the Calumet River on the Southeast Side. Their over-limit discharges were larger (median 55% over the limit, against 17%) and were solids, chlorine and metals, while violations elsewhere were mostly warm cooling water from downtown towers. Illinois EPA does record its water actions in EPA's system, so this is not just missing state records; the responses that came were mostly from U.S. EPA in 2021–2025, more than a year late. None of these sites paid a water penalty since 2010; nor did the downtown towers with the most water violations, so water penalties are rare citywide. Small numbers, so a lead to check. Details, definitions and caveats: [docs/findings.md](docs/findings.md).

## The app

Live at [vigilancia-chicago.streamlit.app](https://vigilancia-chicago.streamlit.app). A Streamlit app with a map of every tract and regulated facility, shaded by EJ status, pollution burden or inspections per resident. Hover a tract or a facility for its numbers. Other tabs compare EJ neighborhoods with the rest of the city (with 95% ranges), and list the repeat violators, water permits and penalties, searchable by site or community area.

```bash
uv sync
uv run streamlit run app/streamlit_app.py
```

It reads the small files in `app/files` (public data, under 1 MB), so it runs without the full download.

## Data

| Source | What it gives |
|---|---|
| [EPA ECHO Exporter](https://echo.epa.gov/tools/data-downloads) | Every regulated facility: location, programs, 5-year inspection and enforcement summary |
| [ECHO ICIS-Air download](https://echo.epa.gov/tools/data-downloads/icis-air-download-summary) | Clean Air Act violations, inspections, formal and informal actions |
| [ECHO RCRAInfo download](https://echo.epa.gov/tools/data-downloads/rcrainfo-download-summary) | Hazardous waste violations, inspections and enforcement |
| [ECHO NPDES download](https://echo.epa.gov/tools/data-downloads/icis-npdes-download-summary) | Water permits, quarterly violations, inspections, enforcement and the links between them |
| [Chicago EJ Index, 2023](https://www.chicago.gov/city/en/depts/env/supp_info/cumulative-impact-assessment.html) | Score for each census tract, from the city's Cumulative Impact Assessment |
| [Census TIGER/Line 2020 tracts](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html) | Tract boundaries |
| [Census TIGER/Line 2020 blocks](https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/) | 2020 population, summed from blocks to tracts |
| [Chicago community areas](https://data.cityofchicago.org/d/igwz-8jzy) | City limits and neighborhood names |

An **EJ neighborhood** follows the city's rule: a tract whose EJ Index score is in the 75th percentile or higher, or in the 70th or higher and sharing a border with a tract in the 75th or higher.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and about 9 GB of disk space.

```bash
uv sync
uv run python scripts/01_download.py      # public data into data/raw
uv run python scripts/02_profile_chicago.py
uv run python scripts/03_count_cases.py
uv run python scripts/04_ej_compare.py
uv run python scripts/05_burden.py
uv run python scripts/06_gap_sites.py
uv run python scripts/07_water.py
uv run python scripts/08_effluent.py    # first run reads 16.8 GB, several minutes
uv run python scripts/09_per_resident.py
uv run python scripts/10_repeat_penalties.py
uv run python scripts/11_app_files.py      # refreshes the app's files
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
| `07_water.py` | Adds water permits: inspections, violation episodes and follow-through |
| `08_effluent.py` | Checks over-limit discharges against EPA's effluent file (keeps only Chicago's rows) |
| `09_per_resident.py` | Inspections, facilities and violations per resident, with 2020 Census population |
| `10_repeat_penalties.py` | Repeat violators and penalties from each program's formal actions |
| `11_app_files.py` | Writes the small files the app reads to `app/files` |
| `app/streamlit_app.py` | The map app |

Outputs go to `data/out`.

## Next

- Refresh with each quarterly ECHO release

## License

MIT
