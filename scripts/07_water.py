"""Add water (Clean Water Act, NPDES) permits, violations and inspections.

Run after 06_gap_sites.py. Permits are placed at their ECHO facility location, and by the water program's own
coordinates only when ECHO has none: those coordinates are often wrong (downtown towers placed in the suburbs).
Permits whose address is the water district's headquarters (100 E. Erie) are mailing addresses and are left out.
A case is an episode: consecutive quarters with a substantive violation (over a discharge limit, or a
single event such as a spill). Late or missing reports are counted apart, as paperwork.
"""

import math
from pathlib import Path

import polars as pl
import shapefile
from shapely import STRtree, points
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
N = RAW / "npdes"
START = pl.date(2010, 1, 1)
WINDOW_END = pl.date(2025, 12, 20)  # one year before the ECHO file date, as in 03_count_cases.py

read = lambda p: pl.read_csv(p, infer_schema=False, encoding="utf8-lossy").with_columns(pl.all().str.strip_chars())
day = lambda c: pl.col(c).str.to_date("%m/%d/%Y", strict=False)

# --- Tracts, EJ flag, burden fifth and community area ---
tr = pl.read_csv(OUT / "tracts_burden.csv", schema_overrides={"GEOID": pl.String}).select("GEOID", "ej", "burden_q", "area")
sf = shapefile.Reader(str(RAW / "tracts" / "tl_2020_17_tract.shp"))
geo = {r.record["GEOID"]: shape(r.shape.__geo_interface__) for r in sf.iterShapeRecords()}
ids = tr["GEOID"].to_list()
polys = [geo[g] for g in ids]
tree = STRtree(polys)

def tract_of(lat, lon):
    lat = lat.cast(pl.Float64, strict=False).fill_null(0).to_numpy()
    lon = lon.cast(pl.Float64, strict=False).fill_null(0).to_numpy()
    p, t = tree.query(points(lon, lat), predicate="within")
    got = [None] * len(lat)
    for i, j in zip(p, t):
        got[i] = ids[j]
    return pl.Series("GEOID", got)

# --- Water permits in Chicago ---
icis = read(N / "ICIS_FACILITIES.csv").filter(pl.col("STATE_CODE") == "IL").unique("NPDES_ID")
icis = icis.with_columns(has_geo=pl.col("GEOCODE_LATITUDE").cast(pl.Float64, strict=False).is_not_null())
icis = icis.with_columns(tract_of(icis["GEOCODE_LATITUDE"], icis["GEOCODE_LONGITUDE"]).alias("geo_tract"))

ex = (pl.scan_csv(RAW / "echo" / "ECHO_EXPORTER.csv", infer_schema=False, encoding="utf8-lossy")
      .filter(pl.col("FAC_STATE") == "IL").select("REGISTRY_ID", "FAC_NAME", "FAC_LAT", "FAC_LONG", "NPDES_IDS").collect())
ex = ex.with_columns(tract_of(ex["FAC_LAT"], ex["FAC_LONG"]).alias("fac_tract"))
ex_ids = (ex.select("REGISTRY_ID", "fac_tract", pl.col("NPDES_IDS").str.split(" ").alias("NPDES_ID")).explode("NPDES_ID")
          .filter(pl.col("NPDES_ID").is_not_null() & (pl.col("NPDES_ID") != "")).unique("NPDES_ID"))

hq = pl.col("LOCATION_ADDRESS").str.to_uppercase().str.contains(r"^100 E\.? ERIE")
mailing = icis.filter(hq)["NPDES_ID"]
sites = (icis.select("NPDES_ID", "FACILITY_NAME", "geo_tract")
         .join(ex_ids, on="NPDES_ID", how="full", coalesce=True)
         .with_columns(GEOID=pl.coalesce("fac_tract", "geo_tract"),
                       placed_by=pl.when(pl.col("fac_tract").is_not_null()).then(pl.lit("facility")).otherwise(pl.lit("water program")))
         .filter(pl.col("GEOID").is_not_null()))
dropped = sites.filter(pl.col("NPDES_ID").is_in(mailing.implode()))
sites = sites.join(dropped.select("NPDES_ID"), on="NPDES_ID", how="anti").join(tr, on="GEOID")

permits = read(N / "ICIS_PERMITS.csv").filter(pl.col("EXTERNAL_PERMIT_NMBR").is_in(sites["NPDES_ID"].implode()))
permits = (permits.with_columns(pl.col("VERSION_NMBR").cast(pl.Int32, strict=False)).sort("VERSION_NMBR")
           .group_by("EXTERNAL_PERMIT_NMBR").last().select(
    NPDES_ID="EXTERNAL_PERMIT_NMBR", major=pl.col("MAJOR_MINOR_STATUS_FLAG") == "M", status="PERMIT_STATUS_CODE",
    ptype=pl.col("PERMIT_TYPE_CODE").replace_strict(
        {"NPD": "individual permit", "GPC": "general permit (mostly stormwater)", "IIU": "industrial user (pretreatment)"},
        default="other")))
sites = sites.join(permits, on="NPDES_ID", how="left").with_columns(pl.col("ptype").fill_null("other"), pl.col("major").fill_null(False))
print(f"Water permits placed in Chicago tracts: {sites.height}")
print(f"  placed by the water program's coordinates (not in the facility file): {(sites['placed_by'] == 'water program').sum()}; "
      f"left out as mailing addresses at the water district's headquarters: {dropped.height} "
      f"({', '.join(sorted(n for n in dropped['FACILITY_NAME'].to_list() if n))})")
print("  " + ", ".join(f"{k}: {n}" for k, n in sites["ptype"].value_counts(sort=True).iter_rows()) + f"; major: {sites['major'].sum()}")
print(f"  in EJ tracts: {sites['ej'].mean():.0%}")
site_ids = sites["NPDES_ID"].implode()

# --- Inspections since 2010 ---
ins = read(N / "NPDES_INSPECTIONS.csv").filter(pl.col("NPDES_ID").is_in(site_ids)).with_columns(d=day("ACTUAL_END_DATE")).filter(pl.col("d") >= START)
ins = ins.join(sites.select("NPDES_ID", "ej", "GEOID", "ptype"), on="NPDES_ID")
per_permit = sites.join(ins.group_by("NPDES_ID").agg(n=pl.len()), on="NPDES_ID", how="left").with_columns(
    pl.col("n").fill_null(0)).with_columns(ever=pl.col("n") > 0)

def wilson(k, n):
    if n == 0:
        return "n/a"
    p, z = k / n, 1.96
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{p:5.0%} ({c - h:.0%} to {c + h:.0%})"

def compare(label, df, flag):
    a, b = df.filter(pl.col("ej")), df.filter(~pl.col("ej"))
    print(f"  {label:46s} EJ {wilson(int(a[flag].sum()), a.height):22s} n={a.height:<5d} | other {wilson(int(b[flag].sum()), b.height):22s} n={b.height}")

print(f"\nWater inspections since 2010: {ins.height} at {ins['NPDES_ID'].n_unique()} permits")
compare("permits inspected at least once since 2010", per_permit, "ever")
for t in ["individual permit", "general permit (mostly stormwater)", "industrial user (pretreatment)"]:
    compare(f"  {t}", per_permit.filter(pl.col("ptype") == t), "ever")
for g, d in [("EJ", per_permit.filter(pl.col("ej"))), ("other", per_permit.filter(~pl.col("ej")))]:
    print(f"  inspections per permit since 2010, {g}: {d['n'].mean():.2f}")

# --- Violations: quarterly history (federal fiscal quarters: Q1 is Oct to Dec of the year before) ---
q = read(N / "NPDES_QNCR_HISTORY.csv").filter(pl.col("NPDES_ID").is_in(site_ids)).with_columns(
    fy=pl.col("YEARQTR").str.slice(0, 4).cast(pl.Int32), fq=pl.col("YEARQTR").str.slice(4, 1).cast(pl.Int32),
    *(pl.col(c).cast(pl.Int32, strict=False).fill_null(0) for c in ["NUME90Q", "NUMSVCD", "NUMCVDT", "NUMPSCH", "NUMD8090Q"]))
q = q.with_columns(qidx=pl.col("fy") * 4 + pl.col("fq") - 1).with_columns(
    qstart=pl.date(pl.when(pl.col("fq") == 1).then(pl.col("fy") - 1).otherwise(pl.col("fy")),
                   pl.when(pl.col("fq") == 1).then(10).otherwise((pl.col("fq") - 1) * 3 - 2), 1),
    substantive=(pl.col("NUME90Q") > 0) | (pl.col("NUMSVCD") > 0) | (pl.col("NUMCVDT") > 0),
    paperwork=(pl.col("NUMPSCH") > 0) | (pl.col("NUMD8090Q") > 0)).filter(pl.col("qstart") >= START)
last_q = q.group_by("NPDES_ID").agg(last_seen=pl.col("qidx").max())

v = q.filter(pl.col("substantive")).sort("NPDES_ID", "qidx").with_columns(
    new=(pl.col("qidx") - pl.col("qidx").shift(1).over("NPDES_ID")).fill_null(99) != 1).with_columns(
    episode=pl.col("new").cum_sum().over("NPDES_ID"))
cases = (v.group_by("NPDES_ID", "episode").agg(
    vdate=pl.col("qstart").min(), first_q=pl.col("qidx").min(), last_q=pl.col("qidx").max(), quarters=pl.len(),
    effluent=(pl.col("NUME90Q") > 0).any(), single_event=(pl.col("NUMSVCD") > 0).any())
    .join(last_q, on="NPDES_ID").with_columns(resolved=pl.col("last_q") < pl.col("last_seen"),
                                              case=pl.concat_str("NPDES_ID", pl.col("episode").cast(pl.String), separator="-"))
    .join(sites.select("NPDES_ID", "FACILITY_NAME", "REGISTRY_ID", "ej", "GEOID", "area", "ptype"), on="NPDES_ID"))

fa = read(N / "NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv").filter(pl.col("NPDES_ID").is_in(site_ids)).select("NPDES_ID", adate=day("SETTLEMENT_ENTERED_DATE"))
ia = read(N / "NPDES_INFORMAL_ENFORCEMENT_ACTIONS.csv").filter(pl.col("NPDES_ID").is_in(site_ids)).select("NPDES_ID", adate=day("ACHIEVED_DATE"))

def follow(c, actions, kind):
    j = c.select("case", "NPDES_ID", "vdate").join(actions, on="NPDES_ID").filter(pl.col("adate") >= pl.col("vdate"))
    return c.join(j.group_by("case").agg((pl.col("adate") <= pl.col("vdate") + pl.duration(days=365)).any().alias(f"{kind}_1y"),
                                         pl.len().gt(0).alias(f"{kind}_ever")), on="case", how="left").with_columns(
        pl.col(f"{kind}_1y").fill_null(False), pl.col(f"{kind}_ever").fill_null(False))

cases = follow(follow(cases, fa, "formal"), ia, "informal").with_columns(
    none_1y=~pl.col("formal_1y") & ~pl.col("informal_1y"))
full = cases.filter(pl.col("vdate") <= WINDOW_END)
print(f"\nWater violation episodes since 2010: {cases.height} at {cases['NPDES_ID'].n_unique()} permits "
      f"(over a discharge limit: {cases['effluent'].sum()}, single events: {cases['single_event'].sum()}); "
      f"median length {cases['quarters'].median()} quarters; EJ share {cases['ej'].mean():.0%}")
print(f"Episodes with a full year to follow up: {full.height}")
compare("formal action within 1 year", full, "formal_1y")
compare("formal action at any point after", full, "formal_ever")
compare("no recorded action within 1 year", full, "none_1y")
compare("ended (a later quarter without violation)", full, "resolved")
print("  episodes per year: " + ", ".join(f"{y}: {n}" for y, n in cases.group_by(pl.col("vdate").dt.year().alias("y")).len().sort("y").iter_rows()))
# Per permit: a few permits have many episodes, so compare permits too
pp = full.group_by("NPDES_ID", "FACILITY_NAME", "ej", "area").agg(
    episodes=pl.len(), any_formal=pl.col("formal_ever").any(), any_formal_1y=pl.col("formal_1y").any(), all_none=pl.col("none_1y").all())
print(f"Per permit ({pp.height} permits with an episode):")
compare("permits with a formal action after a violation", pp, "any_formal")
compare("permits with a formal action within 1 year", pp, "any_formal_1y")
compare("permits never acted on within 1 year", pp, "all_none")
with pl.Config(tbl_rows=8, fmt_str_lengths=42, tbl_width_chars=200):
    print(pp.sort("episodes", descending=True).head(8))
paper = q.filter(pl.col("paperwork")).join(sites.select("NPDES_ID", "ej"), on="NPDES_ID")
print(f"Paperwork quarters (late or missing reports) since 2010: {paper.height} at {paper['NPDES_ID'].n_unique()} permits, EJ share {paper['ej'].mean():.0%}")

# Direct link: single-event violations and the actions recorded against them
se = read(N / "NPDES_SE_VIOLATIONS.csv").filter(pl.col("NPDES_ID").is_in(site_ids)).with_columns(d=day("SINGLE_EVENT_VIOLATION_DATE")).filter(pl.col("d") >= START)
links = read(N / "NPDES_VIOLATION_ENFORCEMENTS.csv").filter(pl.col("NPDES_VIOLATION_ID").is_in(se["NPDES_VIOLATION_ID"].implode()))
se = se.join(links.group_by("NPDES_VIOLATION_ID").agg(
    linked=pl.len() > 0, formal=pl.col("ACTIVITY_TYPE_DESC").is_in(["Administrative - Formal", "Judicial"]).any()),
    on="NPDES_VIOLATION_ID", how="left").with_columns(pl.col("linked", "formal").fill_null(False)).join(sites.select("NPDES_ID", "ej"), on="NPDES_ID")
print(f"\nSingle-event violations since 2010: {se.height}; with an action linked directly: {se['linked'].mean():.0%}; formal: {se['formal'].mean():.0%}")
compare("single events with a linked action", se, "linked")

# --- All three programs together: who gets inspected ---
fac = pl.read_csv(OUT / "facilities_ej.csv", schema_overrides={"GEOID": pl.String, "REGISTRY_ID": pl.String})
wins = ins.filter(pl.col("REGISTRY_ID").is_not_null()).group_by("REGISTRY_ID").agg(n_water=pl.len())
fac = fac.join(wins, on="REGISTRY_ID", how="left").with_columns(pl.col("n_water").fill_null(0)).with_columns(
    n_all=pl.col("n_insp") + pl.col("n_water")).with_columns(ever_all=pl.col("n_all") > 0)
fac = fac.join(tr.select("GEOID", "burden_q"), on="GEOID")
print("\nAll three programs (air, hazardous waste, water), active facilities:")
compare("inspected at least once since 2010 (air and waste)", fac, "ever")
compare("inspected at least once since 2010 (all three)", fac, "ever_all")
print("  inspections per facility by burden fifth (all three programs):")
for b in range(1, 6):
    row = []
    for flag, name in [(True, "EJ"), (False, "other")]:
        d = fac.filter((pl.col("burden_q") == b) & (pl.col("ej") == flag))
        row.append(f"{name} {d['n_all'].mean():.2f} (n={d.height})" if d.height else f"{name} -")
    print(f"    fifth {b}: " + " | ".join(row))

gap = pl.read_csv(OUT / "gap_sites.csv", infer_schema=False).filter(pl.col("group") == "gap")
gap_tracts = gap["GEOID"].unique()
g_ins = ins.filter(pl.col("GEOID").is_in(gap_tracts.implode()))
print(f"\nGap tracts from 06_gap_sites.py: {gap_tracts.len()}; with a water inspection since 2010: {g_ins['GEOID'].n_unique()} "
      f"({g_ins.height} inspections); water permits there now: {sites.filter(pl.col('GEOID').is_in(gap_tracts.implode())).height}")

cases.write_csv(OUT / "water_cases_ej.csv")
per_permit.select("NPDES_ID", "FACILITY_NAME", "REGISTRY_ID", "GEOID", "area", "ej", "ptype", "major", "status", "n", "ever").write_csv(OUT / "water_permits_ej.csv")
fac.write_csv(OUT / "facilities_ej_all_programs.csv")
