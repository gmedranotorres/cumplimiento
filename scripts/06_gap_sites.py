"""What kinds of sites are in the high-burden tracts with no inspection since 2010?

Run after 05_burden.py. Gap tracts: highest burden fifth, 5 or more active facilities, no inspection since 2010.
They are compared with the other highest-burden tracts that have 5 or more facilities.
"""

from pathlib import Path

import openpyxl
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"

# Industry titles (Census NAICS 2022)
naics = {str(r[1]): r[2].strip().rstrip("T").strip() for r in
         openpyxl.load_workbook(RAW / "naics_2022_codes.xlsx", read_only=True).worksheets[0].iter_rows(values_only=True)
         if isinstance(r[1], int)}

t = pl.read_csv(OUT / "tracts_burden.csv", schema_overrides={"GEOID": pl.String})
top = t.filter((pl.col("burden_q") == 5) & (pl.col("facilities") >= 5)).with_columns(
    group=pl.when(pl.col("inspections") == 0).then(pl.lit("gap")).otherwise(pl.lit("inspected")))
fac = pl.read_csv(OUT / "facilities_ej.csv", schema_overrides={"GEOID": pl.String, "REGISTRY_ID": pl.String})
fac = fac.join(top.select("GEOID", "group", "area"), on="GEOID")

keep = ["REGISTRY_ID", "FAC_NAME", "FAC_STREET", "AIR_FLAG", "NPDES_FLAG", "RCRA_FLAG", "CAA_PERMIT_TYPES",
        "RCRA_PERMIT_TYPES", "CWA_PERMIT_TYPES", "FAC_NAICS_CODES", "RCRA_NAICS", "CAA_NAICS", "FAC_DATE_LAST_INSPECTION",
        "FAC_QTRS_WITH_NC", "FAC_INFORMAL_COUNT", "FAC_FORMAL_ACTION_COUNT", "DFR_URL"]
ex = (pl.scan_csv(RAW / "echo" / "ECHO_EXPORTER.csv", infer_schema=False, encoding="utf8-lossy")
      .filter(pl.col("REGISTRY_ID").is_in(fac["REGISTRY_ID"].implode())).select(keep).collect())
d = fac.join(ex, on="REGISTRY_ID")

first_code = lambda c: pl.col(c).str.extract(r"(\d{6})")
d = d.with_columns(code=pl.coalesce(first_code("FAC_NAICS_CODES"), first_code("RCRA_NAICS"), first_code("CAA_NAICS")))
d = d.with_columns(
    code4=pl.col("code").str.slice(0, 4),
    waste_class=pl.when(pl.col("RCRA_FLAG") != "Y").then(None)
    .when(pl.col("RCRA_PERMIT_TYPES").str.contains("TSDF")).then(pl.lit("treatment, storage or disposal"))
    .when(pl.col("RCRA_PERMIT_TYPES").str.contains(r"\bLQG")).then(pl.lit("large generator"))
    .when(pl.col("RCRA_PERMIT_TYPES").str.contains(r"\bSQG")).then(pl.lit("small generator"))
    .when(pl.col("RCRA_PERMIT_TYPES").str.contains("VSQG|CESQG")).then(pl.lit("very small generator"))
    .when(pl.col("RCRA_PERMIT_TYPES").str.contains("Transporter")).then(pl.lit("transporter"))
    .otherwise(pl.lit("other or none listed")),
    air_class=pl.when(pl.col("AIR_FLAG") != "Y").then(None)
    .when(pl.col("CAA_PERMIT_TYPES").str.contains("^Major|, Major|Major Emissions")).then(pl.lit("major"))
    .when(pl.col("CAA_PERMIT_TYPES").str.contains("Synthetic Minor")).then(pl.lit("synthetic minor"))
    .when(pl.col("CAA_PERMIT_TYPES").str.contains("Minor")).then(pl.lit("minor"))
    .otherwise(pl.lit("unknown class")),
    last_insp=pl.col("FAC_DATE_LAST_INSPECTION").str.to_date("%m/%d/%Y", strict=False),
    title=pl.col("code").str.slice(0, 4).replace_strict(naics, default="no industry code"),
)

# Industry codes are missing for most sites and often wrong (office towers coded as manufacturing),
# so sites are also sorted by name. Rough: checked by hand for the gap tracts only, and too coarse
# to compare groups (a third of the inspected tracts' sites stay unsorted). First match wins.
KINDS = [
    ("pharmacy or store", r"CVS|WALGREEN|JEWEL|TARGET|WALMART|HOME DEPOT|LOWE'S|COSTCO|KMART|NORDSTROM|BED BATH|PETCO|TRADER JOE|FOOD 4 LESS|MARIANO|DOMINICK|PEP BOYS|ADVANCE AUTO PARTS|AUTOZONE|O'REILLY|SAFEWAY|ALDI|BEST BUY|SEARS|MENARDS"),
    ("auto repair or body shop", r"AUTO|BODY|COLLISION|CRASH|MIDAS|REBUILD|CARBURETOR|CAR WASH|TIRE|MUFFLER|TRUCK SALES|MOTORS"),
    ("gas station", r"\bBP\b|SHELL|AMOCO|MARATHON|CITGO|MOBIL|GAS |GAS$|ROAD RANGER|SPEEDWAY|SUNOCO|CLARK|PHILLIPS 66|\bSVC\b|SVCS"),
    ("dry cleaner", r"CLEANERS|NORGETOWN|LAUNDR"),
    ("school, park, church or museum", r"SCHOOL|ELEMENTARY|ACAD|\bPARK\b|MUSEUM|CHURCH|CONSERVATORY|GOLD DOME|LIBRARY|POST OFFICE|USPS|CHARIT|TEMPLE|COLLEGE|UNIVERSITY|INSTITUTE|BD ED|HOMES"),
    ("transit, rail, airport or utility", r"TRANSIT|METRA|\bRR\b|RAILROAD|STATION|AMTRAK|PASSENGER|BELL TELEPHONE|AT&T|VERIZON|COMED|WATER REC|MWRD|RECLAM|UTILITIES|AVIATION|AIRLINE|BRIDGE|CTA|CITY OF|CHICAGO DOT|FLEET|CENTRIO|ENERGY"),
    ("office building or hotel", r"RIVERSIDE|LASALLE|ORLEANS|BUILDING|\bMART\b|HOTEL|TOWER|PLAZA|PROPERTY|PROPERTIES|SUITES|PENISULA|PENINSULA|REALTY|PARCEL|INVESTMENT|DEVELOPMENT|TRUST|LINKEDIN|KINGSBURY|\bW CHICAGO\b|MARINA"),
    ("metal, scrap or manufacturing", r"MFG|METAL|SCRAP|RECYCL|PRODUCTS|INDUSTRIES|PLASTI|WOODWORK|MILLWORK|PRINTING|PANEL|PALLET|COSMETIC|DAIRY|WEBBING|DYNACRON|STEAMSHIP|OIL CO|WAREHOUSE|EQUIPMENT"),
    ("other company", r"CORP|INC\b|CO\b|LTD|COMPANY|LLC|ENTERPRISES|SERVICE"),
]
kind = pl.lit("other")
for label, pattern in reversed(KINDS):
    kind = pl.when(pl.col("FAC_NAME").str.to_uppercase().str.contains(pattern)).then(pl.lit(label)).otherwise(kind)
d = d.with_columns(kind=kind)

def share(df, col):
    n = df.height
    return df.group_by(col).len().with_columns(share=pl.col("len") / n).sort("len", descending=True)

for g in ["gap", "inspected"]:
    x = d.filter(pl.col("group") == g)
    print(f"\n==== {g.upper()} tracts: {top.filter(pl.col('group') == g).height} tracts, {x.height} active facilities "
          f"({x.height / top.filter(pl.col('group') == g).height:.1f} per tract)")
    print(f"programs: air {(x['AIR_FLAG'] == 'Y').mean():.0%}, water {(x['NPDES_FLAG'] == 'Y').mean():.0%}, "
          f"hazardous waste {(x['RCRA_FLAG'] == 'Y').mean():.0%}")
    with pl.Config(tbl_rows=12, float_precision=2, fmt_str_lengths=60):
        print("hazardous waste class (of waste sites):"); print(share(x.filter(pl.col("RCRA_FLAG") == "Y"), "waste_class"))
        print("air class (of air sites):"); print(share(x.filter(pl.col("AIR_FLAG") == "Y"), "air_class"))
        if g == "gap":
            print("kind of site (sorted by name):"); print(share(x, "kind"))
    pre = x.filter(pl.col("last_insp").is_not_null())
    print(f"with any inspection date on record (any program, water included): {pre.height} of {x.height}; "
          f"median year {pre['last_insp'].dt.year().median() if pre.height else '-'}")
    print(f"in violation in the last 3 years: {(x['FAC_QTRS_WITH_NC'].cast(pl.Int32, strict=False) > 0).sum()}")

gap = d.filter(pl.col("group") == "gap")
print("\nGap tracts, larger sites and sites with recent violations:")
with pl.Config(tbl_rows=20, fmt_str_lengths=45, tbl_width_chars=220):
    print(gap.filter(pl.col("major") | (pl.col("FAC_QTRS_WITH_NC").cast(pl.Int32, strict=False) > 0))
          .select("area", "FAC_NAME", "title", "air_class", "waste_class", "FAC_QTRS_WITH_NC", "last_insp"))
print("\nGap tracts, by tract:")
with pl.Config(tbl_rows=25, fmt_str_lengths=50, tbl_width_chars=220):
    print(gap.group_by("GEOID", "area").agg(
        sites=pl.len(), main_kind=pl.col("kind").mode().first(),
        very_small_or_none=pl.col("waste_class").is_in(["very small generator", "other or none listed"]).sum(),
    ).join(top.select("GEOID", "ej", "burden"), on="GEOID").sort("sites", descending=True))

d.drop("DFR_URL").write_csv(OUT / "gap_sites.csv")
