"""Repeat violators and penalties: which sites keep violating, and what formal actions cost them.

Run after 08_effluent.py. A site is an ECHO facility (registry id), or a water permit when the permit has no facility
record. Violation cases are the air, hazardous waste and water cases built in 03, 04 and 07. Penalties come from the
formal actions files of each program, settled since 2010, in dollars of the year they were set (no inflation
adjustment). Hazardous waste uses the final penalty, not the proposed one. An action that names more than one site
in the country may carry one total for all of them: those are counted, but shown apart. Records with the same
site, program, date and amount are one action entered twice, and are counted once.
"""

import math
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
START = pl.date(2010, 1, 1)

read = lambda p: pl.read_csv(p, infer_schema=False, encoding="utf8-lossy").with_columns(pl.all().str.strip_chars())
day = lambda c: pl.col(c).str.to_date("%m/%d/%Y", strict=False)
money = lambda c: pl.col(c).cast(pl.Float64, strict=False).fill_null(0)

def wilson(k, n, z=1.96):
    if n == 0:
        return "-"
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{p:.0%} [{max(0, c - h):.0%}–{min(1, c + h):.0%}] ({k} of {n})"

# --- Sites: facility tract and EJ flag, program ids for each ---
fac = pl.read_csv(OUT / "facilities_ej.csv", infer_schema=False).select("REGISTRY_ID", "FAC_NAME", "GEOID", ej=pl.col("ej") == "true")
scope = pl.read_csv(OUT / "chicago_facilities_in_scope.csv", infer_schema=False).select("REGISTRY_ID", "AIR_IDS", "RCRA_IDS", "community_area")
fac = fac.join(scope, on="REGISTRY_ID", how="left")
water = pl.read_csv(OUT / "water_permits_ej.csv", infer_schema=False).select(
    "NPDES_ID", "REGISTRY_ID", "FACILITY_NAME", "GEOID", "area", ej=pl.col("ej") == "true")
water = water.with_columns(site=pl.coalesce("REGISTRY_ID", "NPDES_ID"))

def id_map(col):
    return (fac.select("REGISTRY_ID", pl.col(col).str.split(" ").alias("pid")).explode("pid")
            .filter(pl.col("pid").is_not_null() & (pl.col("pid") != "")).unique("pid").rename({"REGISTRY_ID": "site"}))

sites = pl.concat([
    fac.select(site="REGISTRY_ID", name="FAC_NAME", area="community_area", ej="ej"),
    water.select("site", name="FACILITY_NAME", area="area", ej="ej"),
]).unique("site", keep="first")

# --- Repeat violators ---
def cases(f, program, key, area):
    return (pl.read_csv(OUT / f, infer_schema=False)
            .select(site=pl.coalesce("REGISTRY_ID", key), program=pl.lit(program), vdate=pl.col("vdate").str.to_date(strict=False),
                    case_area=area, case_ej=pl.col("ej") == "true"))

# Each case file carries its own tract and EJ flag, so cases at sites missing from the facility table still count.
cs = (pl.concat([cases("air_cases_ej.csv", "air", "id", "community_area"), cases("rcra_cases_ej.csv", "waste", "id", "community_area"),
                 cases("water_cases_ej.csv", "water", "NPDES_ID", "area")])
      .join(sites, on="site", how="left")
      .with_columns(ej=pl.coalesce("ej", "case_ej"), area=pl.coalesce("area", "case_area"), name=pl.col("name").fill_null(pl.col("site"))))
per_site = cs.group_by("site").agg(
    pl.first("name"), pl.first("area"), pl.first("ej"), cases=pl.len(),
    air=(pl.col("program") == "air").sum(), waste=(pl.col("program") == "waste").sum(), water=(pl.col("program") == "water").sum(),
    first=pl.col("vdate").min(), last=pl.col("vdate").max())
print(f"Violation cases since 2010: {cs.height} at {per_site.height} sites")

print("\nAmong sites with a violation since 2010:")
for label, cond in [("2 or more cases", pl.col("cases") >= 2), ("5 or more cases", pl.col("cases") >= 5)]:
    a, b = per_site.filter(pl.col("ej")), per_site.filter(~pl.col("ej"))
    print(f"  {label:18s} EJ {wilson(a.filter(cond).height, a.height):26s} | other {wilson(b.filter(cond).height, b.height)}")
for g, d in per_site.group_by("ej"):
    d = d.sort("cases", descending=True)
    top = d.head(max(1, round(d.height / 10)))
    print(f"  {'EJ' if g[0] else 'other'}: {d['cases'].sum()} cases at {d.height} sites; the top tenth of sites ({top.height}) "
          f"hold {top['cases'].sum() / d['cases'].sum():.0%} of the cases")

# --- Penalties since 2010 ---
air_map, rcra_map = id_map("AIR_IDS"), id_map("RCRA_IDS")
fa = read(RAW / "icis-air" / "ICIS-AIR_FORMAL_ACTIONS.csv")
fa_n = fa.group_by("ENF_IDENTIFIER").agg(n_sites=pl.col("PGM_SYS_ID").n_unique())
air_pen = (fa.join(air_map, left_on="PGM_SYS_ID", right_on="pid").join(fa_n, on="ENF_IDENTIFIER")
           .select("site", action="ENF_IDENTIFIER", date=day("SETTLEMENT_ENTERED_DATE"), penalty=money("PENALTY_AMOUNT"),
                   agency=pl.when(pl.col("STATE_EPA_FLAG") == "E").then(pl.lit("U.S. EPA")).otherwise(pl.lit("State")),
                   kind="ACTIVITY_TYPE_DESC", n_sites="n_sites", program=pl.lit("air")))

re = read(RAW / "rcra" / "RCRA_ENFORCEMENTS.csv")
re_n = re.group_by("ENFORCEMENT_IDENTIFIER", "ENFORCEMENT_ACTION_DATE", "ENFORCEMENT_AGENCY").agg(n_sites=pl.col("ID_NUMBER").n_unique())
tier = pl.col("ENFORCEMENT_TYPE").str.slice(2, 1).cast(pl.Int32, strict=False)
waste_pen = (re.join(rcra_map, left_on="ID_NUMBER", right_on="pid").filter(tier.is_between(2, 7))
             .join(re_n, on=["ENFORCEMENT_IDENTIFIER", "ENFORCEMENT_ACTION_DATE", "ENFORCEMENT_AGENCY"])
             .select("site", action=pl.concat_str("ID_NUMBER", "ENFORCEMENT_IDENTIFIER", "ENFORCEMENT_TYPE", "ENFORCEMENT_ACTION_DATE"),
                     date=day("ENFORCEMENT_ACTION_DATE"), penalty=money("FMP_AMOUNT"),
                     agency=pl.when(pl.col("ENFORCEMENT_AGENCY").str.starts_with("E")).then(pl.lit("U.S. EPA")).otherwise(pl.lit("State")),
                     kind="ENFORCEMENT_DESC", n_sites=pl.lit(1, pl.UInt32), program=pl.lit("waste")))
# Hazardous waste identifiers repeat across sites (001, 002...), so they are not used to find multi-site actions.

nf = read(RAW / "npdes" / "NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv")
nf_n = nf.group_by("ENF_IDENTIFIER").agg(n_sites=pl.col("NPDES_ID").n_unique())
water_pen = (nf.join(water.select("NPDES_ID", "site"), on="NPDES_ID").join(nf_n, on="ENF_IDENTIFIER")
             .select("site", action="ENF_IDENTIFIER", date=day("SETTLEMENT_ENTERED_DATE"),
                     penalty=money("FED_PENALTY_ASSESSED_AMT") + money("STATE_LOCAL_PENALTY_AMT"),
                     agency=pl.when(pl.col("AGENCY") == "State").then(pl.lit("State")).otherwise(pl.lit("U.S. EPA")),
                     kind="ENF_TYPE_DESC", n_sites="n_sites", program=pl.lit("water")))

pen = (pl.concat([air_pen, waste_pen, water_pen]).filter(pl.col("date") >= START)
       .unique(["site", "program", "action"])
       # The air file often holds two records for one settlement (same site, date and amount, two action numbers)
       .unique(["site", "program", "date", "penalty"]).join(sites, on="site", how="inner")
       .with_columns(multi=pl.col("n_sites") > 1))
paid = pen.filter(pl.col("penalty") > 0)
multi = paid.filter(pl.col("multi")).unique(["program", "action"])  # one total, however many Chicago sites it names
one = paid.filter(~pl.col("multi"))
print(f"\nFormal actions since 2010 at these sites: {pen.height}; with a penalty: {paid.height}")
print(f"  single-site actions: {one.height}, ${one['penalty'].sum():,.0f}")
print(f"  actions naming more than one site in the country: {multi.height}, ${multi['penalty'].sum():,.0f} counted once "
      f"(at {paid.filter(pl.col('multi')).height} Chicago sites; the amount may cover sites elsewhere)")

cfg = pl.Config(tbl_rows=25, tbl_cols=20, float_precision=0, tbl_width_chars=220, fmt_str_lengths=40, thousands_separator=True)
with cfg:
    print("\nFormal actions since 2010, by program (penalty totals and medians from single-site actions):")
    print(pen.group_by("program", "ej").agg(
        actions=pl.len(), with_penalty=(pl.col("penalty") > 0).sum(),
        total=pl.col("penalty").filter((pl.col("penalty") > 0) & ~pl.col("multi")).sum(),
        median_penalty=pl.col("penalty").filter((pl.col("penalty") > 0) & ~pl.col("multi")).median(),
        epa_share=(pl.col("agency") == "U.S. EPA").mean() * 100).sort("program", "ej"))
    print("\nPenalties in single-site actions, EJ or not:")
    print(one.group_by("ej").agg(penalties=pl.len(), sites=pl.col("site").n_unique(), total=pl.col("penalty").sum(),
                                 median=pl.col("penalty").median(), mean=pl.col("penalty").mean(),
                                 over_100k=(pl.col("penalty") >= 100_000).sum()).sort("ej"))

# --- Do repeat violators get penalized? ---
site_pen = paid.group_by("site").agg(penalties=pl.len(), total=pl.col("penalty").sum())
ps = per_site.join(site_pen, on="site", how="left").with_columns(pl.col("penalties", "total").fill_null(0))
print("\nSites with a violation since 2010 that paid any penalty since 2010:")
for label, cond in [("all violating sites", pl.col("cases") >= 1), ("1 case", pl.col("cases") == 1),
                    ("2 to 4 cases", pl.col("cases").is_between(2, 4)), ("5 or more cases", pl.col("cases") >= 5)]:
    d = ps.filter(cond)
    a, b = d.filter(pl.col("ej")), d.filter(~pl.col("ej"))
    print(f"  {label:20s} EJ {wilson(a.filter(pl.col('penalties') > 0).height, a.height):26s} | "
          f"other {wilson(b.filter(pl.col('penalties') > 0).height, b.height)}")

with cfg:
    print("\nMost violation cases since 2010:")
    print(ps.sort("cases", "total", descending=True).head(20).select(
        pl.col("name").str.slice(0, 34), "area", "ej", "cases", "air", "waste", "water", "penalties", "total", "last"))
    print("\nLargest penalties since 2010:")
    print(paid.sort("penalty", descending=True).head(15).select(
        pl.col("name").str.slice(0, 34), "area", "ej", "program", "agency", "date", "penalty", "n_sites"))

ps.sort("cases", descending=True).write_csv(OUT / "repeat_violators.csv")
pen.sort("date").write_csv(OUT / "penalties.csv")
