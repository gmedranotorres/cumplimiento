# Findings so far

ECHO files dated December 20, 2026. Chicago EJ Index Version 1.0 (data file of October 4, 2023). Ranges in brackets are 95% Wilson intervals.

## 1. Can the data answer the question?

**Facilities.** 10,872 ECHO facilities fall inside Chicago's 77 community areas. 4,108 are active and in the air, water or hazardous waste programs: 1,753 air, 252 water and 2,928 hazardous waste (777 in more than one). Locations are good: median accuracy 30 meters, 154 off by more than 1 km.

**The ECHO Exporter alone is too thin.** Its counts cover only 5 years for inspections and enforcement and 12 quarters for violations. Only 127 Chicago facilities had a recent violation and 61 a formal action.

**The program history files fix that.** They list each violation and action with dates:

| Since 2010 | Air | Hazardous waste |
|---|---|---|
| Violation cases | 280 at 176 sites | 93 at 76 sites |
| Formal action within a year | 58% | 3% |
| Formal action at any point after | 81% | 21% |
| Only an informal action within a year | 40% | 53% |
| No recorded action within a year | 2% | 43% |
| Back in compliance | 89% (median 186 days) | 76% (median 200 days) |
| Inspections | 1,871 at 549 sites | 583 at 342 sites |

Only cases through December 2025 count toward the follow-up shares, so each has a full year. Illinois records few hazardous waste violations in Chicago: some years have none. This was checked against sites listed under the city name Chicago.

## 2. EJ neighborhoods and the rest of the city

233 of 792 tracts are EJ neighborhoods: 198 in the 75th percentile or higher, and 35 in the 70th or higher bordering one of them. They hold 34% of the active facilities.

**Who gets inspected**

| | EJ | Rest of city |
|---|---|---|
| Larger facilities (major air, large waste generator or treatment site) | 6% | 2% |
| Inspected at least once since 2010 | 21% [19–23%] | 10% [9–11%] |
| ...larger facilities only | 79% [69–87%] (n=76) | 54% [42–66%] (n=59) |
| ...smaller facilities only | 17% [15–19%] | 9% [8–10%] |
| Inspected in the last 5 years | 7% [6–9%] | 4% [4–5%] |
| Inspections per facility since 2010 | 0.96 | 0.30 |

**What follows a violation**

| | EJ | Rest of city |
|---|---|---|
| Air: formal action within a year | 60% [51–67%] (n=136) | 57% [48–65%] (n=128) |
| Air: back in compliance | 90% [83–94%] | 88% [81–92%] |
| Air: median days to resolve | 192 | 173 |
| Hazardous waste: formal action within a year | 4% [1–14%] (n=47) | 3% [0–14%] (n=37) |
| Hazardous waste: formal action at any point after | 30% [19–44%] | 11% [4–25%] |
| Hazardous waste: no recorded action within a year | 40% [28–55%] | 49% [33–64%] |

**Reading.** The expected story, less enforcement in EJ neighborhoods, does not show up. Facilities there are inspected about twice as often, within each size group too. Follow-through on air violations is about the same. Hazardous waste cases are too few to tell.

Better questions for the next step:
1. Is the extra attention in proportion to the burden? Compare inspections with each tract's pollution burden score from the EJ Index.
2. Does more inspection change outcomes? Repeat violations, penalties, time to compliance.

## 3. Inspections and pollution burden

Each tract has a pollution burden score (0 to 10) in the Chicago EJ Index. Tracts are split into fifths by that score, about 158 each. Script: `05_burden.py`.

| Burden fifth | EJ share of tracts | Facilities | Larger facilities | Share of all inspections | Inspections per facility | Share of facilities inspected |
|---|---|---|---|---|---|---|
| 1 (lowest) | 0% | 414 | 5 | 2% | 0.10 | 5% |
| 2 | 7% | 507 | 6 | 3% | 0.12 | 6% |
| 3 | 34% | 596 | 13 | 8% | 0.27 | 10% |
| 4 | 47% | 761 | 20 | 14% | 0.39 | 12% |
| 5 (highest) | 59% | 1,744 | 91 | 73% | 0.88 | 20% |

**Inspections follow burden, and almost all of it is the highest fifth.** Those 159 tracts hold 41% of facilities and two thirds of the larger ones, and they got 73% of inspections since 2010.

**But the burden score partly counts the facilities themselves.** Half of it ("environmental conditions") is built from nearby toxic release, risk management, hazardous waste and heavy industrial sites. Rank correlations across the 792 tracts:

| Score | With inspections | With number of facilities | With inspections per facility |
|---|---|---|---|
| Pollution burden | +0.37 | +0.38 | +0.34 |
| Environmental conditions (facility-based half) | +0.47 | +0.50 | +0.44 |
| Environmental exposures (PM2.5, ozone, diesel, cancer risk, toxic releases, traffic, lead) | +0.14 | +0.13 | +0.14 |
| Population characteristics (socioeconomic, health) | 0.00 | -0.09 | 0.00 |

Inspections track where regulated industry is, not how polluted the air is or who lives there. That is expected, since inspections are tied to permits, but it means places with heavy traffic and diesel and few permitted sites get little inspection attention.

**At the same burden, EJ or not** (inspections per facility since 2010):

| Burden fifth | EJ | Rest of city |
|---|---|---|
| 2 | 0.23 (22 facilities) | 0.11 (485) |
| 3 | 0.33 (181) | 0.25 (415) |
| 4 | 0.49 (341) | 0.31 (420) |
| 5 (highest) | 1.32 (811) | 0.50 (933) |

Two checks, since South Deering and New City alone got 29% of all inspections and EJ tracts in the top fifth hold more larger facilities (56 against 35):

| Share of smaller facilities inspected since 2010 | EJ | Rest of city |
|---|---|---|
| Fifth 3 | 10% | 9% |
| Fifth 4 | 9% | 12% |
| Fifth 5 | 22% | 12% |
| Fifth 5, without South Deering and New City | 19% | 11% |

**Reading.** The EJ gap is real but sits in the highest-burden tracts, the industrial corridors on the Southeast and Southwest Sides. In middle-burden tracts EJ status makes little difference, and smaller facilities in EJ tracts of the fourth fifth were, if anything, inspected a bit less (9% against 12%, small numbers).

**Gaps.** 68 of the 159 highest-burden tracts had no inspection since 2010, 23 of them with 5 or more active facilities. Those 23 are spread across 17 community areas (Near North Side has 4), and 9 are EJ tracts. None holds more than 2 larger facilities, so the next step is to check what kinds of sites they are.

## 4. What is in the gap tracts

The 23 highest-burden tracts with 5 or more active facilities and no air or hazardous waste inspection since 2010, compared with the 83 highest-burden tracts that had one. Script: `06_gap_sites.py`.

| | Gap tracts | Inspected tracts |
|---|---|---|
| Active facilities | 218 (9.5 per tract) | 1,405 (16.9 per tract) |
| Hazardous waste sites that are very small generators | 82% | 66% |
| Hazardous waste sites that are large generators or treatment sites | 2% (3) | 6% (54) |
| Air sites that are major or synthetic minor sources | 2% (1) | 8% (55) |
| In violation in the last 3 years | 6 | 76 |

**The gap is mostly small, everyday sites.** Sorted by name (checked by hand): transit, rail, airport and utility sites 15%, pharmacies and stores 15%, schools, parks, churches and museums 12%, office buildings and hotels 11%, gas stations 11%, metal, scrap and manufacturing 10%, auto repair and body shops 9%, dry cleaners 2%. Most are very small waste generators, which EPA and Illinois EPA rarely inspect by design.

**A few sites are worth a closer look:**
- Metal recyclers in Austin (Greenway Metal Recycling, Industrial Metals & Scrap) and small metal and plastics manufacturers in Brighton Park, Armour Square and West Town.
- Three large hazardous waste generators with no inspection on record: the CTA South Shops in Chatham, and two in Near West Side and Irving Park.
- The 6 sites with recent violations are all downtown buildings with water permits for cooling water (Riverside Plaza, North LaSalle, the Reid Murdoch Building, a district energy plant, a hotel tower). Their water inspections are not counted here, and 8 gap sites did have a water inspection since 2010.

**Data problems this turned up:**
- Three regional water reclamation plants (Calumet, Kirie, Egan) are placed in Near North Side, at or near the water district's headquarters. Locations can be a mailing address, not the site.
- Several "active" sites have closed (Dominick's, Bed Bath & Beyond, Kmart, Amoco-branded stations). ECHO's active flag lags.
- 60% of gap sites have no industry code, and office towers with boilers are often coded as manufacturing.

## 5. Water permits (Clean Water Act)

Script: `07_water.py`. 328 water permits sit in Chicago tracts, 42% of them in EJ tracts: 228 general permits (mostly industrial stormwater), 48 individual discharge permits, 28 industrial users that discharge to the sewer system, 24 other. Five permits listed at the water district's headquarters (100 E. Erie) are mailing addresses and are left out.

A water **case** is an episode: consecutive quarters with a substantive violation, over a discharge limit or a single event such as a spill. Late or missing reports (2,056 permit-quarters at 95 permits) are counted apart as paperwork.

**Inspections are about equal.** 30% of permits in EJ tracts and 28% elsewhere had a water inspection since 2010. Individual permits: 86% against 88%. Adding water to air and hazardous waste barely moves the earlier comparison (22% of facilities inspected in EJ tracts, 12% elsewhere).

**Follow-through is not.** 123 episodes since 2010 at 38 permits. For the 116 with a full year of follow-up:

| | EJ | Rest of city |
|---|---|---|
| Episodes with formal action within 1 year | 2% [0–12%] (n=45) | 13% [7–22%] (n=71) |
| Episodes with formal action at any point after | 29% [18–43%] | 59% [48–70%] |
| Episodes with no recorded action within 1 year | 82% [69–91%] | 41% [30–52%] |
| Episodes that ended | 93% | 94% |

A few permits have many episodes, so the fairer comparison is by permit:

| 35 permits with an episode | EJ (13) | Rest of city (22) |
|---|---|---|
| Any formal action after a violation | 46% [23–71%] | 64% [43–80%] |
| Never acted on within 1 year | 62% [36–82%] (8) | 5% [1–22%] (1) |

Seven of the eight EJ permits never acted on are industrial sites on the Southeast Side along the Calumet River, in South Deering and East Side: a steel tube mill (15 episodes), a power plant, a chemical plant, a metal shredder and three bulk or rail terminals. Most permits elsewhere with violations are downtown office and hotel towers with cooling-water permits, which got warning letters or formal actions.

**Reading.** This is the first place the expected gap shows up: water violations at industrial sites in EJ neighborhoods went without any recorded response far more often. The neighborhood is the same Southeast Side corridor that gets the most air inspections. The counts are small (13 permits), so this is a lead to check, not a conclusion.

**Checks:**
- Single-event violations link directly to their actions. 79% of the 71 since 2010 have one, about the same in EJ tracts (78%) and elsewhere (79%).
- Over-limit results, from EPA's effluent file (script `08_effluent.py`): 166 since 2010 at 17 permits. Only 2 of the 160 with a full year of follow-up have an action linked directly, both at one EJ permit. In Chicago, actions on discharge violations are recorded against the permit, not the single result, so the direct link cannot confirm or rule out the gap.
- Illinois EPA can act under state law without entering it in EPA's system. Checked December 2026 (below): for these permits it does enter its water actions, so missing records are an unlikely explanation.

**State records for the eight Southeast Side permits** (checked December 23, 2026):

- **Illinois EPA records its water actions in EPA's system.** State warning letters and consent orders appear for these same permits: PVS Chemical (consent order 1998), Chicago Shredding (letter 2012, consent order 2014), Chicago Rail and Port (letters 2019 and 2021, consent order 2019).
- **Illinois EPA Document Explorer** (the agency's online archive) has only permit documents from the Bureau of Water for these facilities, and no water compliance or enforcement files. It also has none for KCBX, which does have a recorded water action, so the archive is incomplete for enforcement and settles nothing either way.
- **Pollution Control Board and Attorney General:** no water enforcement case naming any of the eight turned up. The Board's case search could not be queried directly, so this rests on searches of its published filings.
- **What did happen, from EPA's own records:**

| Permit | Violations since 2010 | Inspections | Actions on record |
|---|---|---|---|
| Atlas Tube (steel tubes) | 15 episodes, 2010–2021 | state 2011, 2013; U.S. EPA 2022 | U.S. EPA letter, Dec 2022 |
| Calumet Energy (power plant) | 7 episodes, 2011–2025 | state 2010–2019 (6); U.S. EPA 2022 | none |
| PVS Chemical | 2012–2014 | state 2010–2016; U.S. EPA 2019 | none since the 1998 order |
| Midwest Generation Fisk (power plant, closed 2012) | 2010–2011 | state 2010–2016; U.S. EPA 2013 | none |
| Chicago Shredding | 2010 | state 2012, 2017 | state letter 2012, consent order 2014 |
| Beelman River Terminals | to 2023 | state 2011, 2016; U.S. EPA 2023 | U.S. EPA compliance order, Apr 2025 |
| Midwest Marine Terminals | to 2022 | U.S. EPA 2021 | U.S. EPA compliance order, Apr 2023 |
| Chicago Rail and Port | 2025 | state 2025 | earlier state letters and order (2019–2021) |

**Reading.** The sites were inspected, mostly by Illinois EPA, but responses to discharge violations were rare and late. When responses came, most were from U.S. EPA during its 2021–2025 focus on Southeast Chicago, more than a year after the violations. Atlas Tube and Calumet Energy went over their limits for years with no state action on record. "No response" here means none in U.S. EPA or Illinois EPA public data: informal contacts kept only in paper files would not show.

**What was over the limit differs, and that sharpens the lead.**

| Over-limit results since 2010 | EJ (63) | Rest of city (97) |
|---|---|---|
| Median amount over the limit | 55% | 17% |
| Main pollutants | suspended solids (29), chlorine (11), zinc (9), pH, ammonia, oil and grease | water temperature (86), pH (11) |

Downtown towers mostly ran cooling water a little too warm, and most got a response. Industrial sites in EJ neighborhoods went over limits for solids, chlorine and metals by larger margins, and most got none on record.

## 6. Per resident

Population from the 2020 Census, summed from blocks to tracts. The 792 tracts hold 2,760,807 people, slightly more than the city's official 2,746,388, because tracts on the city line are counted whole. Inspections here are all three programs (air, hazardous waste, water) since 2010. Rates are group totals over group residents, not averages of tract rates.

| Per 1,000 residents | EJ (755,158 people, 27%) | Rest of city (2,005,649) |
|---|---|---|
| Regulated facilities | 1.79 | 1.33 |
| Inspections since 2010 | 1.85 | 0.45 |
| Violation cases since 2010 (air, waste, water) | 0.31 | 0.12 |
| Residents in a tract with no inspection since 2010 | 60% | 72% |

Per resident, EJ neighborhoods get about four times the inspections, more than their extra facilities explain (about a third more facilities per resident). That fits sections 2 and 3: inspections go where the larger, regulated sites are.

**Same burden, per resident.**

| Burden fifth | EJ inspections per 1,000 | Other | EJ residents with none in their tract | Other |
|---|---|---|---|---|
| 1 (lowest) | – | 0.08 | – | 87% |
| 2 | 0.13 | 0.11 | 59% | 84% |
| 3 | 0.50 | 0.31 | 79% | 68% |
| 4 | 0.67 | 0.45 | 70% | 66% |
| 5 (highest) | 3.82 | 1.97 | 41% | 32% |

In the top three fifths, EJ tracts get more inspections per resident, yet a larger share of their residents live in a tract that had none. The inspections pile up in a few EJ tracts with heavy industry, and many EJ tracts around them see none.

**Exposures.** Inspections per resident rise with the exposures score (air, diesel, cancer risk, traffic, lead), from 0.40 in the lowest fifth to 1.65 in the highest. Still, 298,282 of the 542,773 people in the highest-exposure fifth (55%) live in a tract with no inspection since 2010. The largest groups are in Near North Side, South Lawndale, Garfield Ridge, West Lawn, Irving Park, North Lawndale, Clearing and Austin. The exposures score is built from air quality, diesel, traffic and lead, much of which comes from roads, rail and old housing that these permit programs do not cover.

## 7. Repeat violators and penalties

A site is an ECHO facility, or a water permit with no facility record. Cases are the air, hazardous waste and water cases from sections 2 and 5: 471 since 2010, at 249 sites. Penalties come from each program's formal actions settled since 2010, in dollars of the year they were set. Hazardous waste uses the final penalty, not the proposed one. The air file often holds two records for one settlement (same site, date and amount); these are counted once.

**Repeat violation looks the same in both groups.**

| Sites with a violation since 2010 | EJ (117 sites) | Rest of city (132) |
|---|---|---|
| 2 or more cases | 39% [31–48%] | 38% [30–46%] |
| 5 or more cases | 6% [3–12%] | 6% [3–12%] |
| Share of cases at the top tenth of sites | 33% | 31% |

**Penalties are more common and larger in EJ neighborhoods, except for water.**

| | EJ | Rest of city |
|---|---|---|
| Violating sites that paid any penalty since 2010 | 35% [27–44%] (41 of 117) | 20% [14–28%] (27 of 132) |
| Air violators penalized in air | 27 of 79 | 20 of 85 |
| Hazardous waste violators penalized in waste | 10 of 37 | 2 of 31 |
| Water violators penalized in water | 2 of 14 | 4 of 23 |
| Single-site penalties: count, median | 56, $22,526 | 35, $15,300 |
| Single-site penalties of $100,000 or more | 14 | 5 |
| Single-site penalty total | $4.7 million | $2.3 million |

Six more penalized actions ($1.7 million counted once) name other sites too, such as chain-wide orders for grocery stores, one order for two power plants under the same owner, and the sewer overflow settlement shared by the water district and the city. Their amounts may cover all the sites, so they are left out of the medians and totals above.

Counting every penalized action once, U.S. EPA set most of the penalty money in EJ neighborhoods: 34 penalized actions and $4.3 million, against 24 state actions and $0.9 million. Elsewhere the state set more penalties (24 against 15), U.S. EPA the larger amounts.

**Most cases since 2010.**

| Site | Area | EJ | Cases | Air / waste / water | Penalties | Total |
|---|---|---|---|---|---|---|
| Atlas Tube | South Deering | yes | 16 | 1 / 0 / 15 | 0 | $0 |
| W-Z NMA Office Owner VIII | Near North Side | no | 10 | 0 / 0 / 10 | 0 | $0 |
| South Chicago Property Development | East Side | yes | 9 | 9 / 0 / 0 | 2 | $358,000 |
| Calumet Energy Power Station | South Deering | yes | 8 | 0 / 0 / 8 | 0 | $0 |
| 300 North LaSalle | Near North Side | no | 8 | 0 / 0 / 8 | 0 | $0 |
| Fleischmann's Vinegar | New City | yes | 7 | 7 / 0 / 0 | 3 | $424,364 |
| MPEA Energy Center | Near South Side | no | 7 | 0 / 0 / 7 | 0 | $0 |
| Prudential Plaza | Loop | no | 7 | 0 / 0 / 7 | 0 | $0 |
| Chicago Specialties | Riverdale | yes | 6 | 0 / 0 / 6 | 0 | $0 |
| River East Plaza | Near North Side | no | 6 | 0 / 0 / 6 | 0 | $0 |

**Reading.** Sites in EJ neighborhoods violate again about as often as sites elsewhere, but when they violate air or hazardous waste rules they are more likely to pay, and pay more, mostly through U.S. EPA. Water is different everywhere: the sites with the most cases are water permits, and none of the top ones paid a water penalty since 2010. Downtown towers ran warm cooling water; Atlas Tube, Calumet Energy and Chicago Specialties are the Southeast Side industrial sites from section 5. The water program's lack of penalties is citywide, but the violations it left unpenalized in EJ neighborhoods were the larger, industrial ones.

## Definitions

- **Case (air):** one record in the ICIS-Air violation history, a federally reportable or high priority violation. Date: the earliest determination date, or the high priority "day zero".
- **Case (hazardous waste):** one site and one date a violation was determined, joining the citations found that day.
- **Formal and informal (hazardous waste):** EPA's action codes. Third character 1 is informal, 2 to 7 formal. Illinois's "Violation Notice" (IL121) is informal.
- **Formal (air):** the ICIS-Air formal actions file, dated by the settlement date. Informal: the informal actions file (mostly notices of violation).
- **Larger facility:** major flag in ECHO, a major air source, or a large quantity generator or treatment, storage and disposal site for hazardous waste.

## Caveats

- The files do not link an action to a specific violation. An action counts if it happened at the same site within a year after the violation, which can overstate follow-through at sites with many violations.
- Inspections count only facilities active today.
- Penalties are in nominal dollars. A penalty settled since 2010 may be for violations found before 2010, and a site counts as penalized whichever violation the penalty was for.
- Water permits are placed at the ECHO facility location. The water program's own coordinates are often wrong (downtown towers placed in the suburbs).
- The EJ rule uses the score's percentile. The city's alders briefing and press coverage describe it that way. Applying it to the raw score would mark only 8 tracts.
- "Contiguous" is read as sharing a border, not only a corner.
- The EJ Index data file is marked preliminary by the city.
- "No recorded action" means none in public U.S. EPA and Illinois EPA data. Informal contacts kept only in Illinois EPA's paper files would not show; Illinois EPA does enter its formal and written water actions in EPA's system.
- In sections 2 to 4, "inspection" means air or hazardous waste. Sections 5 and 6 add water.
- Some facility locations are mailing addresses, and the active flag lags closures.
- Sections 3 and 4 compare tracts by counts and rank correlations. Section 6 adds population, but residents of a tract are not always the people most exposed to a site in it: a facility on a tract line affects both sides.
