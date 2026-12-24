"""Inspections and violations per resident, with 2020 Census population by tract.

Run after 07_water.py. Rates are group totals (all inspections over all residents in the group), not averages of
tract rates: a few industrial tracts have almost no residents and would swamp an average.
"""

from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"

pop = pl.read_csv(RAW / "census_2020_tract_population.csv", schema_overrides={"GEOID": pl.String})
t = pl.read_csv(OUT / "tracts_burden.csv", schema_overrides={"GEOID": pl.String})
water_insp = (pl.read_csv(OUT / "water_permits_ej.csv", schema_overrides={"GEOID": pl.String})
              .group_by("GEOID").agg(water_inspections=pl.col("n").sum()))
water_cases = (pl.read_csv(OUT / "water_cases_ej.csv", infer_schema=False)
               .group_by("GEOID").agg(water_cases=pl.len()))

t = (t.join(pop, on="GEOID", how="left").join(water_insp, on="GEOID", how="left").join(water_cases, on="GEOID", how="left")
     .with_columns(pl.col("water_inspections", "water_cases").fill_null(0))
     .with_columns(all_inspections=pl.col("inspections") + pl.col("water_inspections"),
                   all_cases=pl.col("cases") + pl.col("water_cases")))
print(f"Tracts: {t.height}; with no population count: {t['population'].null_count()}; "
      f"residents: {t['population'].sum():,}; tracts under 500 residents: {t.filter(pl.col('population') < 500).height}")

def rates(df, by):
    return df.group_by(by).agg(
        tracts=pl.len(), residents=pl.col("population").sum(), facilities=pl.col("facilities").sum(),
        inspections=pl.col("all_inspections").sum(), cases=pl.col("all_cases").sum(),
        residents_no_insp=pl.col("population").filter(pl.col("all_inspections") == 0).sum(),
    ).with_columns(
        facilities_per_1k=pl.col("facilities") / pl.col("residents") * 1000,
        inspections_per_1k=pl.col("inspections") / pl.col("residents") * 1000,
        cases_per_1k=pl.col("cases") / pl.col("residents") * 1000,
        inspections_per_facility=pl.col("inspections") / pl.col("facilities"),
        share_residents_no_insp=pl.col("residents_no_insp") / pl.col("residents"),
    ).sort(by)

cfg = pl.Config(tbl_rows=12, tbl_cols=20, float_precision=2, tbl_width_chars=220)
with cfg:
    print("\nAll three programs (air, hazardous waste, water), inspections and violation cases since 2010:")
    print(rates(t, ["ej"]).select("ej", "tracts", "residents", "facilities_per_1k", "inspections_per_1k",
                                  "cases_per_1k", "inspections_per_facility", "share_residents_no_insp"))
    print("\nBy pollution burden fifth:")
    print(rates(t, ["burden_q", "ej"]).select("burden_q", "ej", "tracts", "residents", "facilities_per_1k",
                                              "inspections_per_1k", "share_residents_no_insp"))
    print("\nBy environmental exposures fifth (air, diesel, cancer risk, traffic, lead; no facility counts):")
    print(rates(t, ["exposure_q"]).select("exposure_q", "tracts", "residents", "facilities_per_1k",
                                          "inspections_per_1k", "share_residents_no_insp"))
    print("\nHighest exposures fifth, EJ or not:")
    print(rates(t.filter(pl.col("exposure_q") == 5), ["ej"]).select(
        "ej", "tracts", "residents", "facilities_per_1k", "inspections_per_1k", "share_residents_no_insp"))

top = t.filter((pl.col("exposure_q") == 5) & (pl.col("all_inspections") == 0))
print(f"\nResidents of the highest-exposure fifth living in a tract with no inspection since 2010: "
      f"{top['population'].sum():,} of {t.filter(pl.col('exposure_q') == 5)['population'].sum():,}")
by_area = (top.group_by("area").agg(residents=pl.col("population").sum(), tracts=pl.len())
           .sort("residents", descending=True))
with cfg:
    print(by_area.head(10))

t.select("GEOID", "area", "ej", "burden_q", "exposure_q", "population", "facilities", "all_inspections",
         "all_cases").write_csv(OUT / "tracts_per_resident.csv")
