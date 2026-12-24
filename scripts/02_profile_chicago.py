"""Keep the ECHO facilities inside Chicago and profile how complete their records are."""

import json
from pathlib import Path

import polars as pl
from shapely import STRtree, points
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
csv_path, areas_path, out_dir = RAW / "echo" / "ECHO_EXPORTER.csv", RAW / "community_areas.geojson", OUT
out_dir.mkdir(parents=True, exist_ok=True)

# 1. Illinois rows near Chicago, everything read as text first
il = (
    pl.scan_csv(csv_path, infer_schema=False, encoding="utf8-lossy")
    .filter(pl.col("FAC_STATE") == "IL")
    .collect()
)
print(f"Illinois facilities: {il.height:,}")

il = il.with_columns(
    pl.col("FAC_LAT").cast(pl.Float64, strict=False),
    pl.col("FAC_LONG").cast(pl.Float64, strict=False),
)
box = il.filter(pl.col("FAC_LAT").is_between(41.6, 42.1) & pl.col("FAC_LONG").is_between(-87.95, -87.5))

# 2. Place each facility in a community area (inside the city or not)
areas = json.load(open(areas_path))["features"]
polys = [shape(f["geometry"]) for f in areas]
names = [f["properties"]["community"].title() for f in areas]
tree = STRtree(polys)
pts = points(box["FAC_LONG"].to_numpy(), box["FAC_LAT"].to_numpy())
pt_idx, poly_idx = tree.query(pts, predicate="within")
area_of = [None] * box.height
for p, a in zip(pt_idx, poly_idx):
    area_of[p] = names[a]
box = box.with_columns(pl.Series("community_area", area_of))
chi = box.filter(pl.col("community_area").is_not_null())

says_chicago = il.filter(pl.col("FAC_CITY").str.to_uppercase().str.strip_chars() == "CHICAGO").height
print(f"Records whose city says CHICAGO: {says_chicago:,}")
print(f"Facilities placed inside Chicago's community areas: {chi.height:,}")

# 3. Scope: active facilities in the air, water or hazardous waste programs
num = lambda c: pl.col(c).cast(pl.Float64, strict=False)
chi = chi.with_columns(
    active=pl.col("FAC_ACTIVE_FLAG") == "Y",
    air=pl.col("AIR_FLAG") == "Y",
    water=pl.col("NPDES_FLAG") == "Y",
    waste=pl.col("RCRA_FLAG") == "Y",
)
scope = chi.filter(pl.col("active") & (pl.col("air") | pl.col("water") | pl.col("waste")))
print(f"\nActive and in the air, water or hazardous waste programs: {scope.height:,}")
print(f"  air (Clean Air Act): {scope['air'].sum():,}")
print(f"  water (Clean Water Act permits): {scope['water'].sum():,}")
print(f"  hazardous waste (RCRA): {scope['waste'].sum():,}")
print(f"  in more than one: {scope.filter((pl.col('air').cast(int)+pl.col('water').cast(int)+pl.col('waste').cast(int))>1).height:,}")

# 4. How complete and how informative the key fields are
def filled(c):
    v = pl.col(c).cast(pl.String)
    return scope.filter(v.is_not_null() & (v.str.strip_chars() != "")).height

print("\nField completeness (share of facilities in scope with a value):")
for c in ["FAC_LAT", "FAC_ACCURACY_METERS", "FAC_INSPECTION_COUNT", "FAC_DATE_LAST_INSPECTION",
          "FAC_FORMAL_ACTION_COUNT", "FAC_QTRS_WITH_NC", "FAC_COMPLIANCE_STATUS",
          "FAC_3YR_COMPLIANCE_HISTORY", "FAC_TOTAL_PENALTIES", "FAC_NAICS_CODES"]:
    print(f"  {c:28s} {filled(c) / scope.height:6.1%}")

s = scope.with_columns(
    insp=num("FAC_INSPECTION_COUNT").fill_null(0),
    formal=num("FAC_FORMAL_ACTION_COUNT").fill_null(0),
    informal=num("FAC_INFORMAL_COUNT").fill_null(0),
    qnc=num("FAC_QTRS_WITH_NC").fill_null(0),
    pen=num("FAC_TOTAL_PENALTIES").fill_null(0),
    acc=num("FAC_ACCURACY_METERS"),
    snc=pl.col("FAC_SNC_FLG") == "Y",
)
viol = s.filter(pl.col("qnc") > 0)
print("\nWhat the records say:")
print(f"  inspected at least once (last 5 years): {s.filter(pl.col('insp') > 0).height:,}")
print(f"  never inspected in that window:         {s.filter(pl.col('insp') == 0).height:,}")
print(f"  in violation in at least 1 of the last 12 quarters: {viol.height:,}")
print(f"  serious violators now (SNC/HPV flag):    {s['snc'].sum():,}")
print(f"  with a formal enforcement action (5 yr): {s.filter(pl.col('formal') > 0).height:,}")
print(f"  with any penalty (5 yr):                 {s.filter(pl.col('pen') > 0).height:,}, total ${s['pen'].sum():,.0f}")
if viol.height:
    fa = viol.filter(pl.col("formal") > 0).height
    inf = viol.filter((pl.col("formal") == 0) & (pl.col("informal") > 0)).height
    print(f"  of facilities with violations: formal action {fa/viol.height:.0%}, only informal {inf/viol.height:.0%}, "
          f"no recorded action {(viol.height-fa-inf)/viol.height:.0%}")
print(f"\nLocation accuracy: median {s['acc'].median()} m; over 1 km: {s.filter(pl.col('acc') > 1000).height:,}; missing: {s['acc'].null_count():,}")

print("\nCompliance status values:")
print(s["FAC_COMPLIANCE_STATUS"].value_counts(sort=True).head(8))

per_area = (
    s.group_by("community_area")
    .agg(facilities=pl.len(), with_violations=(pl.col("qnc") > 0).sum(), formal_actions=(pl.col("formal") > 0).sum())
    .sort("facilities", descending=True)
)
print(f"\nCommunity areas with facilities: {per_area.height} of 77")
print(f"Facilities per area: median {per_area['facilities'].median()}, min {per_area['facilities'].min()}, max {per_area['facilities'].max()}")
print(f"Areas with fewer than 10 facilities with violations: {per_area.filter(pl.col('with_violations') < 10).height}")
print(per_area.head(8))

scope.write_csv(out_dir / "chicago_facilities_in_scope.csv")
per_area.write_csv(out_dir / "by_community_area.csv")
