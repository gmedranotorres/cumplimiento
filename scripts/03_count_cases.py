"""Count Chicago air and hazardous waste violation cases since 2010 and what followed them."""

import json
from pathlib import Path

import polars as pl
from shapely import STRtree, points
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
exporter, areas_path, air, rcra, out = RAW / "echo" / "ECHO_EXPORTER.csv", RAW / "community_areas.geojson", RAW / "icis-air", RAW / "rcra", OUT
START = pl.date(2010, 1, 1)
# The ECHO files used here are dated Dec 20, 2026. After a fresh download, move both dates.
WINDOW_END = pl.date(2025, 12, 20)  # violations late enough to have a full year of follow-up

read = lambda p: pl.read_csv(p, infer_schema=False, encoding="utf8-lossy").with_columns(pl.all().str.strip_chars())
def day(c):
    return pl.coalesce(pl.col(c).str.to_date("%m/%d/%Y", strict=False), pl.col(c).str.to_date("%m-%d-%Y", strict=False))

# --- Chicago facilities: placed in a community area from their coordinates ---
areas = json.load(open(areas_path))["features"]
polys = [shape(f["geometry"]) for f in areas]
names = [f["properties"]["community"].title() for f in areas]
tree = STRtree(polys)

def place(df, lat, lon):
    df = df.with_columns(pl.col(lat).cast(pl.Float64, strict=False).alias("_lat"),
                         pl.col(lon).cast(pl.Float64, strict=False).alias("_lon")).filter(
        pl.col("_lat").is_between(41.6, 42.1) & pl.col("_lon").is_between(-87.95, -87.5))
    p, a = tree.query(points(df["_lon"].to_numpy(), df["_lat"].to_numpy()), predicate="within")
    got = [None] * df.height
    for i, j in zip(p, a):
        got[i] = names[j]
    return df.with_columns(pl.Series("community_area", got)).filter(pl.col("community_area").is_not_null())

fac = place(pl.scan_csv(exporter, infer_schema=False, encoding="utf8-lossy").filter(pl.col("FAC_STATE") == "IL")
            .select("REGISTRY_ID", "FAC_NAME", "FAC_LAT", "FAC_LONG", "AIR_IDS", "RCRA_IDS").collect(), "FAC_LAT", "FAC_LONG")

def ids(col):
    return (fac.select("REGISTRY_ID", "community_area", pl.col(col).str.split(" ").alias("id"))
            .explode("id").filter(pl.col("id").is_not_null() & (pl.col("id") != "")).unique("id"))

air_ids, rcra_ids = ids("AIR_IDS"), ids("RCRA_IDS")
print(f"Chicago facilities (active or closed): {fac.height:,}; air IDs {air_ids.height:,}; hazardous waste IDs {rcra_ids.height:,}")

# Cross-check: hazardous waste sites placed by their own coordinates
rf = place(read(rcra / "RCRA_FACILITIES.csv").filter(pl.col("STATE_CODE") == "IL"), "LATITUDE83", "LONGITUDE83")
missing = rf.join(rcra_ids, left_on="ID_NUMBER", right_on="id", how="anti")
print(f"Hazardous waste sites inside Chicago by their own coordinates: {rf.height:,}; not linked through the facility file: {missing.height:,}")
rcra_ids = pl.concat([rcra_ids, missing.select(pl.lit(None, pl.String).alias("REGISTRY_ID"), "community_area",
                                               pl.col("ID_NUMBER").alias("id"))])

def summary(label, cases):
    full = cases.filter(pl.col("vdate") <= WINDOW_END)
    pct = lambda c: f"{full[c].mean():.0%}"
    print(f"\n=== {label} ===")
    print(f"Cases since 2010: {cases.height:,} at {cases['id'].n_unique():,} sites; community areas with a case: {cases['community_area'].n_unique()}")
    print(f"Cases with a full year to follow up (through Dec 2025): {full.height:,}")
    print(f"  formal action within 1 year: {pct('formal_1y')};  ever after: {pct('formal_ever')}")
    print(f"  informal action only (1 year): {pct('informal_only_1y')}")
    print(f"  no recorded action within 1 year: {pct('none_1y')}")
    print(f"  back in compliance (resolved): {pct('resolved')}; median days to resolve: {full['days_to_resolve'].median()}")
    years = cases.group_by(pl.col("vdate").dt.year().alias("year")).len().sort("year")
    print("  cases per year: " + ", ".join(f"{y}: {n}" for y, n in years.iter_rows()))

def follow(cases, actions, kind):
    """Flag, for each case, a later action of this kind at the same site."""
    j = cases.select("case", "id", "vdate").join(actions, on="id").filter(pl.col("adate") >= pl.col("vdate"))
    return cases.join(j.group_by("case").agg(
        (pl.col("adate") <= pl.col("vdate") + pl.duration(days=365)).any().alias(f"{kind}_1y"),
        pl.len().gt(0).alias(f"{kind}_ever")), on="case", how="left").with_columns(
        pl.col(f"{kind}_1y").fill_null(False), pl.col(f"{kind}_ever").fill_null(False))

def finish(c):
    return c.with_columns(informal_only_1y=pl.col("informal_1y") & ~pl.col("formal_1y"),
                          none_1y=~pl.col("informal_1y") & ~pl.col("formal_1y"))

# --- Hazardous waste (RCRA): a case is one site and one date a violation was found ---
v = read(rcra / "RCRA_VIOLATIONS.csv").join(rcra_ids, left_on="ID_NUMBER", right_on="id").rename({"ID_NUMBER": "id"})
v = v.with_columns(vdate=day("DATE_VIOLATION_DETERMINED"), rtc=day("ACTUAL_RTC_DATE")).filter(pl.col("vdate") >= START)
r_cases = v.group_by("id", "vdate").agg(
    pl.first("community_area"), pl.first("REGISTRY_ID"), citations=pl.len(),
    resolved=pl.col("rtc").is_not_null().all(), last_rtc=pl.col("rtc").max(),
    agency=pl.col("VIOL_DETERMINED_BY_AGENCY").first()).with_columns(
    case=pl.concat_str("id", pl.col("vdate").cast(pl.String)),
    days_to_resolve=pl.when(pl.col("resolved")).then((pl.col("last_rtc") - pl.col("vdate")).dt.total_days()))

e = read(rcra / "RCRA_ENFORCEMENTS.csv").filter(pl.col("ID_NUMBER").is_in(rcra_ids["id"].implode()))
desc = pl.col("ENFORCEMENT_DESC").str.to_uppercase()
# EPA's action codes: third character 1 = informal, 2 to 7 = formal (8 and up are referrals and other)
tier = pl.col("ENFORCEMENT_TYPE").str.slice(2, 1).cast(pl.Int32, strict=False)
e = e.with_columns(adate=day("ENFORCEMENT_ACTION_DATE"), id=pl.col("ID_NUMBER"),
                   informal=tier == 1, formal=tier.is_between(2, 7))
print("\nHazardous waste action types at Chicago sites (informal = True):")
print(e.group_by("ENFORCEMENT_TYPE", "ENFORCEMENT_DESC", "informal", "formal").len().sort("len", descending=True).head(25))
r_cases = follow(r_cases, e.filter(pl.col("formal")).select("id", "adate"), "formal")
r_cases = finish(follow(r_cases, e.filter(pl.col("informal")).select("id", "adate"), "informal"))
summary("Hazardous waste (RCRA)", r_cases)
print("  found by: " + ", ".join(f"{'state' if k == 'S' else 'EPA'} {n}" for k, n in r_cases["agency"].value_counts().iter_rows()))

# --- Air (ICIS-Air): a case is one violation record (FRV or high priority) ---
vh = read(air / "ICIS-AIR_VIOLATION_HISTORY.csv").join(air_ids, left_on="PGM_SYS_ID", right_on="id").rename({"PGM_SYS_ID": "id"})
a_cases = vh.with_columns(vdate=pl.coalesce(day("EARLIEST_FRV_DETERM_DATE"), day("HPV_DAYZERO_DATE")),
                          res=day("HPV_RESOLVED_DATE")).filter(pl.col("vdate") >= START).with_columns(
    case=pl.col("ACTIVITY_ID"), resolved=pl.col("res").is_not_null(),
    days_to_resolve=(pl.col("res") - pl.col("vdate")).dt.total_days())
air_list = air_ids["id"].implode()
fa = read(air / "ICIS-AIR_FORMAL_ACTIONS.csv").filter(pl.col("PGM_SYS_ID").is_in(air_list)).select(
    id="PGM_SYS_ID", adate=day("SETTLEMENT_ENTERED_DATE"))
ia = read(air / "ICIS-AIR_INFORMAL_ACTIONS.csv").filter(pl.col("PGM_SYS_ID").is_in(air_list)).select(
    id="PGM_SYS_ID", adate=day("ACHIEVED_DATE"))
a_cases = finish(follow(follow(a_cases, fa, "formal"), ia, "informal"))
summary("Air (Clean Air Act)", a_cases)
print("  type: " + ", ".join(f"{k}: {n}" for k, n in a_cases["ENF_RESPONSE_POLICY_CODE"].value_counts().iter_rows()))
print(f"  resolved field filled mostly for high priority cases: HPV {a_cases.filter(pl.col('ENF_RESPONSE_POLICY_CODE')=='HPV')['resolved'].mean():.0%}, "
      f"FRV {a_cases.filter(pl.col('ENF_RESPONSE_POLICY_CODE')=='FRV')['resolved'].mean():.0%}")

# --- Both, by community area ---
both = pl.concat([r_cases.select("community_area", "id", "vdate", "formal_1y", "none_1y").with_columns(program=pl.lit("waste")),
                  a_cases.select("community_area", "id", "vdate", "formal_1y", "none_1y").with_columns(program=pl.lit("air"))])
by_area = both.group_by("community_area").agg(cases=pl.len(), sites=pl.col("id").n_unique(),
                                              formal_1y=pl.col("formal_1y").sum()).sort("cases", descending=True)
print(f"\nBoth programs: {both.height:,} cases in {by_area.height} of 77 community areas")
print(f"Cases per area: median {by_area['cases'].median()}, areas with 30 or more: {by_area.filter(pl.col('cases') >= 30).height}, under 10: {77 - by_area.filter(pl.col('cases') >= 10).height}")
print(by_area.head(10))

# --- Inspections since 2010, for the who-gets-inspected question ---
ev = read(rcra / "RCRA_EVALUATIONS.csv").join(rcra_ids, left_on="ID_NUMBER", right_on="id").with_columns(d=day("EVALUATION_START_DATE")).filter(pl.col("d") >= START)
ce = read(air / "ICIS-AIR_FCES_PCES.csv").join(air_ids, left_on="PGM_SYS_ID", right_on="id").with_columns(d=day("ACTUAL_END_DATE")).filter(pl.col("d") >= START)
print(f"\nInspections since 2010: hazardous waste {ev.height:,} at {ev['ID_NUMBER'].n_unique():,} sites "
      f"(found a violation: {(ev['FOUND_VIOLATION'] == 'Y').sum():,}); air {ce.height:,} at {ce['PGM_SYS_ID'].n_unique():,} sites")
insp = pl.concat([ev.select("community_area"), ce.select("community_area")]).group_by("community_area").len()
print(f"Inspections per community area: median {insp['len'].median()}, fewest {insp['len'].min()}, areas with any: {insp.height} of 77")

out.mkdir(parents=True, exist_ok=True)
r_cases.write_csv(out / "rcra_cases.csv")
a_cases.drop("POLLUTANT_DESCS", "PROGRAM_DESCS").write_csv(out / "air_cases.csv")
by_area.write_csv(out / "cases_by_community_area.csv")
