"""Tag Chicago tracts as EJ neighborhoods, place facilities in tracts, and compare EJ and other neighborhoods."""

import math
from pathlib import Path

import openpyxl
import polars as pl
import shapefile
from shapely import STRtree, points
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
wb_path = RAW / "Chicago-EJ-Index-Values_2023.10.04.xlsx"
tracts_shp = RAW / "tracts" / "tl_2020_17_tract.shp"
exporter, air, rcra, cases_dir = RAW / "echo" / "ECHO_EXPORTER.csv", RAW / "icis-air", RAW / "rcra", OUT
START = pl.date(2010, 1, 1)

# --- 1. EJ Index scores and the city's EJ neighborhood rule ---
rows = list(openpyxl.load_workbook(wb_path, read_only=True, data_only=True)["Indicator Values, Scores"].iter_rows(values_only=True))
ej = pl.DataFrame([dict(zip(rows[0], r)) for r in rows[1:] if r[0]]).select(
    GEOID=pl.col("CT_FIPS").cast(pl.Int64).cast(pl.String), score=pl.col("CEJI_SCORE"), pctile=pl.col("CEJI_SCORE_PCTILE"))

sf = shapefile.Reader(str(tracts_shp))
geo = {r.record["GEOID"]: shape(r.shape.__geo_interface__) for r in sf.iterShapeRecords() if r.record["COUNTYFP"] == "031"}
ids = ej["GEOID"].to_list()
missing = [g for g in ids if g not in geo]
print(f"EJ Index tracts: {len(ids)}; matched to 2020 boundaries: {len(ids) - len(missing)}")
polys = [geo[g] for g in ids]
pct = dict(zip(ids, ej["pctile"].to_list()))

# Contiguous = shares a border (not just a corner) with a tract scoring 75 or more
tree = STRtree(polys)
core = {g for g in ids if pct[g] >= 75}
def borders_core(i):
    for j in tree.query(polys[i], predicate="intersects"):
        if i != j and ids[j] in core and polys[i].intersection(polys[j]).length > 1e-7:
            return True
    return False
ej_flag = {g: (pct[g] >= 75) or (pct[g] >= 70 and borders_core(i)) for i, g in enumerate(ids)}
ej = ej.with_columns(ej=pl.col("GEOID").replace_strict(ej_flag))
print(f"EJ neighborhoods: {sum(ej_flag.values())} tracts ({len(core)} at 75 or more, "
      f"{sum(ej_flag.values()) - len(core)} added as 70 or more next to one)")

def tract_of(lat, lon):
    lat = lat.cast(pl.Float64, strict=False).fill_null(0).to_numpy()
    lon = lon.cast(pl.Float64, strict=False).fill_null(0).to_numpy()
    p, t = tree.query(points(lon, lat), predicate="within")
    got = [None] * len(lat)
    for i, j in zip(p, t):
        got[i] = ids[j]
    return pl.Series("GEOID", got)

# --- 2. Facilities and program sites placed in tracts ---
read = lambda p: pl.read_csv(p, infer_schema=False, encoding="utf8-lossy").with_columns(pl.all().str.strip_chars())
fac = (pl.scan_csv(exporter, infer_schema=False, encoding="utf8-lossy").filter(pl.col("FAC_STATE") == "IL").collect())
fac = fac.with_columns(tract_of(fac["FAC_LAT"], fac["FAC_LONG"])).filter(pl.col("GEOID").is_not_null()).join(ej, on="GEOID")
print(f"Facilities placed in Chicago tracts: {fac.height:,}")

def site_map(col):
    return (fac.select("REGISTRY_ID", "GEOID", "ej", pl.col(col).str.split(" ").alias("id")).explode("id")
            .filter(pl.col("id").is_not_null() & (pl.col("id") != "")).unique("id"))
air_sites, rcra_sites = site_map("AIR_IDS"), site_map("RCRA_IDS")
rf = read(rcra / "RCRA_FACILITIES.csv").filter(pl.col("STATE_CODE") == "IL")
rf = rf.with_columns(tract_of(rf["LATITUDE83"], rf["LONGITUDE83"])).filter(pl.col("GEOID").is_not_null()).join(ej, on="GEOID")
extra = rf.join(rcra_sites, left_on="ID_NUMBER", right_on="id", how="anti").select(
    pl.lit(None, pl.String).alias("REGISTRY_ID"), "GEOID", "ej", pl.col("ID_NUMBER").alias("id"))
rcra_sites = pl.concat([rcra_sites, extra])

# --- helpers for plain comparisons ---
def wilson(k, n):
    if n == 0:
        return "n/a"
    p, z = k / n, 1.96
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{p:5.0%} ({c - h:.0%} to {c + h:.0%})"

def compare(label, df, flag):
    a, b = df.filter(pl.col("ej")), df.filter(~pl.col("ej"))
    ka, kb = int(a[flag].sum()), int(b[flag].sum())
    print(f"  {label:44s} EJ {wilson(ka, a.height):22s} n={a.height:<5d} | other {wilson(kb, b.height):22s} n={b.height}")

# --- 3. Who is regulated where ---
scope = fac.filter((pl.col("FAC_ACTIVE_FLAG") == "Y") & ((pl.col("AIR_FLAG") == "Y") | (pl.col("NPDES_FLAG") == "Y") | (pl.col("RCRA_FLAG") == "Y")))
num = lambda c: pl.col(c).cast(pl.Float64, strict=False).fill_null(0)
pop_share = ej.filter(pl.col("ej")).height / ej.height
print(f"\nEJ tracts are {pop_share:.0%} of tracts. Active air/water/waste facilities: {scope.height:,}, "
      f"{scope['ej'].mean():.0%} of them in EJ tracts")
scope = scope.with_columns(
    major=(pl.col("FAC_MAJOR_FLAG") == "Y").fill_null(False) | pl.col("CAA_PERMIT_TYPES").str.contains("Major").fill_null(False)
          | pl.col("RCRA_PERMIT_TYPES").str.contains("LQG|TSDF").fill_null(False),
    insp5=num("FAC_INSPECTION_COUNT") > 0, viol=num("FAC_QTRS_WITH_NC") > 0)

# Inspections since 2010 from the history files, rolled up to each facility
ev = read(rcra / "RCRA_EVALUATIONS.csv").with_columns(d=pl.col("EVALUATION_START_DATE").str.to_date("%m/%d/%Y", strict=False)).filter(pl.col("d") >= START)
ce = read(air / "ICIS-AIR_FCES_PCES.csv").with_columns(d=pl.col("ACTUAL_END_DATE").str.to_date("%m-%d-%Y", strict=False)).filter(pl.col("d") >= START)
insp = pl.concat([ev.join(rcra_sites, left_on="ID_NUMBER", right_on="id").select("REGISTRY_ID"),
                  ce.join(air_sites, left_on="PGM_SYS_ID", right_on="id").select("REGISTRY_ID")])
insp = insp.filter(pl.col("REGISTRY_ID").is_not_null()).group_by("REGISTRY_ID").agg(n_insp=pl.len())
scope = scope.join(insp, on="REGISTRY_ID", how="left").with_columns(pl.col("n_insp").fill_null(0)).with_columns(ever=pl.col("n_insp") > 0)

print("\nWho gets inspected (active facilities; share with 95% range):")
compare("larger facilities (major, LQG or TSDF)", scope, "major")
compare("inspected at least once since 2010", scope, "ever")
compare("inspected in the last 5 years", scope, "insp5")
for kind, d in [("larger facilities only", scope.filter(pl.col("major"))), ("smaller facilities only", scope.filter(~pl.col("major")))]:
    compare(f"  inspected since 2010, {kind}", d, "ever")
for g, d in [("EJ", scope.filter(pl.col("ej"))), ("other", scope.filter(~pl.col("ej")))]:
    print(f"  inspections per facility since 2010, {g}: mean {d['n_insp'].mean():.2f}")

# --- 4. What follows a violation ---
WINDOW_END = pl.date(2025, 12, 20)  # one year before the ECHO file date, as in 03_count_cases.py
print("\nWhat followed a violation (cases through Dec 2025, so each has a full year):")
for label, f, sites in [("Air", "air_cases.csv", air_sites), ("Hazardous waste", "rcra_cases.csv", rcra_sites)]:
    c = pl.read_csv(cases_dir / f, infer_schema=False).with_columns(
        pl.col("vdate").str.to_date(), *(pl.col(x) == "true" for x in ["formal_1y", "formal_ever", "none_1y", "resolved"]))
    c = c.drop("ej", strict=False).join(sites.select("id", "ej", "GEOID"), on="id", how="left")
    print(f" {label}: {c.height} cases, {c['ej'].null_count()} not placed in a tract; EJ share {c['ej'].mean():.0%}")
    c = c.filter(pl.col("ej").is_not_null() & (pl.col("vdate") <= WINDOW_END))
    compare("formal action within 1 year", c, "formal_1y")
    compare("formal action at any point after", c, "formal_ever")
    compare("no recorded action within 1 year", c, "none_1y")
    compare("back in compliance", c, "resolved")
    for g, d in [("EJ", c.filter(pl.col("ej"))), ("other", c.filter(~pl.col("ej")))]:
        print(f"    median days to resolve, {g}: {d['days_to_resolve'].cast(pl.Float64, strict=False).median()}")
    c.write_csv(cases_dir / f.replace(".csv", "_ej.csv"))

ej.write_csv(cases_dir / "ej_tracts.csv")
scope.select("REGISTRY_ID", "FAC_NAME", "GEOID", "ej", "major", "ever", "n_insp", "insp5", "viol").write_csv(cases_dir / "facilities_ej.csv")
