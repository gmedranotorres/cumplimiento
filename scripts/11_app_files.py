"""Write the small files the map app reads (app/files), from the outputs of scripts 04 to 10.

All of it is public data, a few MB, kept in git so the app runs without the 9 GB download.
"""

import json
import math
from pathlib import Path

import polars as pl
import shapefile
from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT, APP = ROOT / "data" / "raw", ROOT / "data" / "out", ROOT / "app" / "files"
APP.mkdir(parents=True, exist_ok=True)
WINDOW_END = pl.date(2025, 12, 20)  # as in 03 and 07
s = {"GEOID": pl.String, "REGISTRY_ID": pl.String, "site": pl.String}

# --- Tracts ---
burden = pl.read_csv(OUT / "tracts_burden.csv", schema_overrides=s).select("GEOID", "pctile", "burden", "exposures")
t = (pl.read_csv(OUT / "tracts_per_resident.csv", schema_overrides=s).join(burden, on="GEOID")
     .rename({"all_inspections": "inspections", "all_cases": "cases"})
     .with_columns(per_1k=(pl.col("inspections") / pl.col("population") * 1000).round(2)))
props = {r["GEOID"]: r for r in t.iter_rows(named=True)}
features = []
for r in shapefile.Reader(str(RAW / "tracts" / "tl_2020_17_tract.shp")).iterShapeRecords():
    g = r.record["GEOID"]
    if g in props:
        geom = shape(r.shape.__geo_interface__).simplify(0.0001, preserve_topology=True)
        m = json.loads(json.dumps(mapping(geom)), parse_float=lambda x: round(float(x), 5))
        features.append({"type": "Feature", "geometry": m, "properties": props[g]})
(APP / "tracts.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")))

# --- Facilities: location, programs, inspections, cases, penalties ---
scope = pl.read_csv(OUT / "chicago_facilities_in_scope.csv", infer_schema=False).select(
    "REGISTRY_ID", lat=pl.col("FAC_LAT").cast(pl.Float64), lon=pl.col("FAC_LONG").cast(pl.Float64),
    area="community_area", air=pl.col("air") == "true", water=pl.col("water") == "true", waste=pl.col("waste") == "true")
sites = pl.read_csv(OUT / "repeat_violators.csv", schema_overrides=s)
fac = (pl.read_csv(OUT / "facilities_ej_all_programs.csv", schema_overrides=s)
       .select("REGISTRY_ID", name="FAC_NAME", ej="ej", larger="major", inspections="n_all", inspected="ever_all")
       .join(scope, on="REGISTRY_ID")
       .join(sites.select(pl.col("site").alias("REGISTRY_ID"), "cases", "penalties", pl.col("total").alias("penalty_total")),
             on="REGISTRY_ID", how="left")
       .with_columns(pl.col("cases", "penalties", "penalty_total").fill_null(0),
                     programs=pl.concat_list(pl.when("air").then(pl.lit("air")), pl.when("water").then(pl.lit("water")),
                                             pl.when("waste").then(pl.lit("hazardous waste"))).list.drop_nulls().list.join(", ")))
fac.drop("air", "water", "waste").write_csv(APP / "facilities.csv")

# --- Sites, penalties, water permits ---
sites.select("name", "area", "ej", "cases", "air", "waste", "water", "penalties", "total", "first", "last").write_csv(APP / "sites.csv")
(pl.read_csv(OUT / "penalties.csv", schema_overrides=s).filter(pl.col("penalty") > 0)
 .select("name", "area", "ej", "program", "agency", "date", "penalty", "n_sites", "kind").sort("date", descending=True)
 .write_csv(APP / "penalties.csv"))
wc = pl.read_csv(OUT / "water_cases_ej.csv", infer_schema=False).with_columns(
    pl.col("vdate").str.to_date(), *(pl.col(c) == "true" for c in ["ej", "formal_1y", "informal_1y", "formal_ever"]))
water = (wc.filter(pl.col("vdate") <= WINDOW_END).with_columns(none_1y=~pl.col("formal_1y") & ~pl.col("informal_1y"))
         .group_by("NPDES_ID", "FACILITY_NAME", "ej", "area", "ptype").agg(
    episodes=pl.len(), first=pl.col("vdate").min(), last=pl.col("vdate").max(),
    never_acted_1y=pl.col("none_1y").all(), formal_ever=pl.col("formal_ever").any()).sort("never_acted_1y", "episodes", descending=True))
water.write_csv(APP / "water_permits.csv")

# --- By burden fifth, EJ or not ---
by = (t.group_by("burden_q", "ej").agg(
    tracts=pl.len(), residents=pl.col("population").sum(), facilities=pl.col("facilities").sum(),
    inspections=pl.col("inspections").sum(),
    residents_no_insp=pl.col("population").filter(pl.col("inspections") == 0).sum())
    .with_columns(per_facility=(pl.col("inspections") / pl.col("facilities")).round(2),
                  per_1k=(pl.col("inspections") / pl.col("residents") * 1000).round(2),
                  share_no_insp=(pl.col("residents_no_insp") / pl.col("residents")).round(3))
    .sort("burden_q", "ej"))
by.write_csv(APP / "by_burden.csv")

# --- Headline numbers, EJ against the rest ---
def pair(df, expr):
    g = df.group_by("ej").agg(v=expr)
    return {("ej" if k else "other"): round(v, 4) for k, v in g.iter_rows()}

summary = {
    "tracts": pair(t, pl.len()),
    "residents": pair(t, pl.col("population").sum()),
    "facilities": pair(fac, pl.len()),
    "inspected": pair(fac, pl.col("inspected").mean()),
    "per_1k": pair(t, pl.col("inspections").sum() / pl.col("population").sum() * 1000),
    "no_insp_residents": pair(t, pl.col("population").filter(pl.col("inspections") == 0).sum() / pl.col("population").sum()),
    "penalized": pair(sites, (pl.col("penalties") > 0).mean()),
    "violating_sites": pair(sites, pl.len()),
    "water_never": pair(water, pl.col("never_acted_1y").mean()),
    "water_never_n": pair(water, pl.col("never_acted_1y").sum()),
    "water_permits_n": pair(water, pl.len()),
    "data_through": "December 20, 2026",
}
(APP / "summary.json").write_text(json.dumps(summary, indent=1))
# --- Key comparisons with 95% Wilson ranges ---
def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)

air = pl.read_csv(OUT / "air_cases_ej.csv", infer_schema=False).filter(pl.col("vdate").str.to_date() <= WINDOW_END)
wp = pl.read_csv(OUT / "water_permits_ej.csv", infer_schema=False)
rows = []
for label, df, ej_col, flag in [
    ("Facilities inspected at least once", fac, "ej", pl.col("inspected")),
    ("Air violations with formal action within a year", air, "ej", pl.col("formal_1y") == "true"),
    ("Water permits inspected at least once", wp, "ej", pl.col("ever") == "true"),
    ("Water permits with a violation never acted on within a year", water, "ej", pl.col("never_acted_1y")),
    ("Violating sites with 2 or more cases", sites, "ej", pl.col("cases") >= 2),
    ("Violating sites that paid a penalty", sites, "ej", pl.col("penalties") > 0),
]:
    df = df.with_columns(_ej=pl.col(ej_col).cast(pl.String) == "true")
    for g, name in [(True, "EJ neighborhoods"), (False, "Rest of the city")]:
        d = df.filter(pl.col("_ej") == g)
        k, n = d.filter(flag).height, d.height
        p, lo, hi = wilson(k, n)
        rows.append({"measure": label, "group": name, "k": k, "n": n, "share": round(p, 4), "low": round(lo, 4), "high": round(hi, 4)})
pl.DataFrame(rows).write_csv(APP / "comparisons.csv")

for f in sorted(APP.iterdir()):
    print(f"{f.name:20s} {f.stat().st_size / 1024:8.0f} KB")
print(json.dumps(summary))
