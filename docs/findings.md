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

## Definitions

- **Case (air):** one record in the ICIS-Air violation history, a federally reportable or high priority violation. Date: the earliest determination date, or the high priority "day zero".
- **Case (hazardous waste):** one site and one date a violation was determined, joining the citations found that day.
- **Formal and informal (hazardous waste):** EPA's action codes. Third character 1 is informal, 2 to 7 formal. Illinois's "Violation Notice" (IL121) is informal.
- **Formal (air):** the ICIS-Air formal actions file, dated by the settlement date. Informal: the informal actions file (mostly notices of violation).
- **Larger facility:** major flag in ECHO, a major air source, or a large quantity generator or treatment, storage and disposal site for hazardous waste.

## Caveats

- The files do not link an action to a specific violation. An action counts if it happened at the same site within a year after the violation, which can overstate follow-through at sites with many violations.
- Inspections cover air and hazardous waste only, and only facilities active today.
- Water permits are not included yet.
- The EJ rule uses the score's percentile. The city's alders briefing and press coverage describe it that way. Applying it to the raw score would mark only 8 tracts.
- "Contiguous" is read as sharing a border, not only a corner.
- The EJ Index data file is marked preliminary by the city.
