"""Compare inspections with each tract's pollution burden from the Chicago EJ Index.

Run after 04_ej_compare.py. Works at the census tract level.
"""

import json
from pathlib import Path

import openpyxl
import polars as pl
import shapefile
from shapely import STRtree
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"

# --- Tract scores: the burden score and its two halves ---
rows = list(openpyxl.load_workbook(RAW / "Chicago-EJ-Index-Values_2023.10.04.xlsx", read_only=True, data_only=True)
            ["Indicator Values, Scores"].iter_rows(values_only=True))
scores = pl.DataFrame([dict(zip(rows[0], r)) for r in rows[1:] if r[0]]).select(
    GEOID=pl.col("CT_FIPS").cast(pl.Int64).cast(pl.String),
    burden=pl.col("POLLUTION_BURDEN_SCORE"),        # 0 to 10, used in the EJ Index
    exposures=pl.col("ENV_EXPOSURES"),              # air, cancer risk, traffic, lead: no facility counts
    conditions=pl.col("ENV_CONDITIONS"),            # nearby facilities and sites
    people=pl.col("POP_CHARACTERISTICS_SCORE"),
)
tracts = pl.read_csv(OUT / "ej_tracts.csv", schema_overrides={"GEOID": pl.String}).join(scores, on="GEOID")

# Name each tract by the community area holding its center
areas = json.load(open(RAW / "community_areas.geojson"))["features"]
area_polys = [shape(f["geometry"]) for f in areas]
area_names = [f["properties"]["community"].title() for f in areas]
area_tree = STRtree(area_polys)
sf = shapefile.Reader(str(RAW / "tracts" / "tl_2020_17_tract.shp"))
name_of = {}
for r in sf.iterShapeRecords():
    if r.record["COUNTYFP"] == "031":
        pt = shape(r.shape.__geo_interface__).representative_point()
        hit = area_tree.query(pt, predicate="within")
        name_of[r.record["GEOID"]] = area_names[hit[0]] if len(hit) else None
tracts = tracts.with_columns(area=pl.col("GEOID").replace_strict(name_of, default=None))

# --- Roll facilities, inspections and cases up to tracts ---
fac = pl.read_csv(OUT / "facilities_ej.csv", schema_overrides={"GEOID": pl.String, "REGISTRY_ID": pl.String})
per = fac.group_by("GEOID").agg(facilities=pl.len(), larger=pl.col("major").sum(),
                                inspected=pl.col("ever").sum(), inspections=pl.col("n_insp").sum())
cases = pl.concat([pl.read_csv(OUT / f, infer_schema=False).select("GEOID") for f in ["air_cases_ej.csv", "rcra_cases_ej.csv"]])
per_cases = cases.filter(pl.col("GEOID").is_not_null()).group_by("GEOID").agg(cases=pl.len())
t = (tracts.join(per, on="GEOID", how="left").join(per_cases, on="GEOID", how="left")
     .with_columns(pl.col("facilities", "larger", "inspected", "inspections", "cases").fill_null(0))
     .with_columns(burden_q=(pl.col("burden").rank("ordinal") * 5 / pl.len()).ceil().cast(pl.Int8),
                   exposure_q=(pl.col("exposures").rank("ordinal") * 5 / pl.len()).ceil().cast(pl.Int8)))

def by_group(col, label):
    g = t.group_by(col).agg(
        tracts=pl.len(), ej_share=pl.col("ej").mean(), facilities=pl.col("facilities").sum(), larger=pl.col("larger").sum(),
        inspections=pl.col("inspections").sum(), inspected=pl.col("inspected").sum(), cases=pl.col("cases").sum(),
    ).sort(col).with_columns(
        insp_per_tract=pl.col("inspections") / pl.col("tracts"),
        insp_per_facility=pl.col("inspections") / pl.col("facilities"),
        share_inspected=pl.col("inspected") / pl.col("facilities"),
        insp_share=pl.col("inspections") / pl.col("inspections").sum(),
    )
    print(f"\n{label} (1 = lowest fifth of tracts, 5 = highest):")
    with pl.Config(tbl_rows=10, tbl_cols=20, float_precision=2, tbl_width_chars=200):
        print(g.select(col, "tracts", "ej_share", "facilities", "larger", "inspections", "insp_share",
                       "insp_per_tract", "insp_per_facility", "share_inspected", "cases"))
    return g

q_burden = by_group("burden_q", "By pollution burden score")
q_exp = by_group("exposure_q", "By environmental exposures only (air, diesel, cancer risk, traffic, lead)")

print("\nRank correlation across all 792 tracts (Spearman):")
for x in ["burden", "exposures", "conditions", "people"]:
    r_tract = t.select(pl.corr(x, "inspections", method="spearman")).item()
    r_fac = t.filter(pl.col("facilities") > 0).select(pl.corr(x, pl.col("inspections") / pl.col("facilities"), method="spearman")).item()
    r_n = t.select(pl.corr(x, "facilities", method="spearman")).item()
    print(f"  {x:11s} with inspections {r_tract:+.2f} | with facilities {r_n:+.2f} | with inspections per facility {r_fac:+.2f}")

# --- Same burden, EJ or not ---
print("\nSame burden band, EJ or not (inspections per facility; tracts in brackets):")
same = t.group_by("burden_q", "ej").agg(tracts=pl.len(), fac=pl.col("facilities").sum(), insp=pl.col("inspections").sum(),
                                        larger=pl.col("larger").sum()).sort("burden_q", "ej")
for q in range(1, 6):
    parts = []
    for flag, name in [(True, "EJ"), (False, "other")]:
        r = same.filter((pl.col("burden_q") == q) & (pl.col("ej") == flag))
        parts.append(f"{name} {r['insp'][0] / r['fac'][0]:.2f} [{r['tracts'][0]} tracts, {r['fac'][0]} fac, {r['larger'][0]} larger]"
                     if r.height and r["fac"][0] else f"{name} -")
    print(f"  burden fifth {q}: " + " | ".join(parts))

# --- Checks: is the EJ gap about facility size, or about the two busiest areas? ---
f = fac.join(t.select("GEOID", "burden_q", "area"), on="GEOID")
def check(d, label):
    g = d.group_by("burden_q", "ej").agg(n=pl.len(), ipf=pl.col("n_insp").mean(), share=pl.col("ever").mean())
    print(label)
    for q in range(2, 6):
        parts = []
        for flag, name in [(True, "EJ"), (False, "other")]:
            r = g.filter((pl.col("burden_q") == q) & (pl.col("ej") == flag))
            parts.append(f"{name} {r['ipf'][0]:.2f} per facility, {r['share'][0]:.0%} inspected (n={r['n'][0]})" if r.height else f"{name} -")
        print(f"  burden fifth {q}: " + " | ".join(parts))
busiest = ["South Deering", "New City"]
check(f.filter(~pl.col("major")), "\nSmaller facilities only:")
check(f.filter(pl.col("major")), "Larger facilities only:")
check(f.filter(~pl.col("area").is_in(busiest) & ~pl.col("major")), "Smaller facilities, without South Deering and New City:")

# --- Gaps: high burden, facilities, little inspection ---
top = t.filter(pl.col("burden_q") == 5)
gaps = top.filter(pl.col("facilities") >= 5).sort("inspections", "facilities", descending=[False, True])
print(f"\nHighest-burden fifth: {top.height} tracts, {top.filter(pl.col('inspections') == 0).height} with no inspection since 2010 "
      f"({top.filter((pl.col('inspections') == 0) & (pl.col('facilities') >= 5)).height} of them with 5 or more facilities)")
with pl.Config(tbl_rows=12, float_precision=1):
    print(gaps.select("GEOID", "area", "ej", "burden", "facilities", "larger", "inspections", "cases").head(12))
print("\nWhere the inspections went (top community areas, share of all inspections since 2010):")
by_area = t.group_by("area").agg(pl.col("inspections").sum(), pl.col("facilities").sum(), burden=pl.col("burden").mean()).with_columns(
    share=pl.col("inspections") / pl.col("inspections").sum()).sort("inspections", descending=True)
with pl.Config(tbl_rows=8, float_precision=2):
    print(by_area.head(8))

t.write_csv(OUT / "tracts_burden.csv")
pl.concat([q_burden.with_columns(measure=pl.lit("burden")).rename({"burden_q": "fifth"}),
           q_exp.with_columns(measure=pl.lit("exposures")).rename({"exposure_q": "fifth"})]).write_csv(OUT / "burden_fifths.csv")
