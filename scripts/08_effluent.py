"""Check water follow-through with violations linked directly to their actions.

Run after 07_water.py. EPA's effluent file (16.8 GB unzipped) lists every reported result over a permit limit,
with a violation ID that links to enforcement actions. The first run keeps only Chicago's permits (slow, once).
"""

import io
import math
import zipfile
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "out"
EFF_ZIP = RAW / "npdes-eff" / "npdes_eff_downloads.zip"
EFF = RAW / "npdes-eff" / "NPDES_EFF_VIOLATIONS_chicago.csv"
START = pl.date(2010, 1, 1)
WINDOW_END = pl.date(2025, 12, 20)  # one year before the ECHO file date

permits = pl.read_csv(OUT / "water_permits_ej.csv", schema_overrides={"GEOID": pl.String, "REGISTRY_ID": pl.String})

if not EFF.exists():
    print("Keeping Chicago's rows from the effluent file (one time, several minutes) ...")
    keys = {f'"{i}",'.encode() for i in permits["NPDES_ID"]}
    with zipfile.ZipFile(EFF_ZIP) as z, z.open(z.namelist()[0]) as src, open(EFF, "wb") as dst:
        dst.write(src.readline())
        for line in io.BufferedReader(src, buffer_size=1 << 24):
            if line.startswith(b'"IL') and line[:12] in keys:
                dst.write(line)

read = lambda p: pl.read_csv(p, infer_schema=False, encoding="utf8-lossy").with_columns(pl.all().str.strip_chars())
eff = read(EFF).with_columns(d=pl.col("MONITORING_PERIOD_END_DATE").str.to_date("%m/%d/%Y", strict=False))
print(f"Chicago rows in the effluent file: {eff.height:,}")
print("Violation types:")
with pl.Config(tbl_rows=12, fmt_str_lengths=60):
    print(eff.group_by("VIOLATION_CODE", "VIOLATION_DESC").len().sort("len", descending=True).head(12))

# Over a limit, since 2010 (E90 = effluent violation; the rest are missing or late reports)
over = eff.filter((pl.col("VIOLATION_CODE") == "E90") & (pl.col("d") >= START)).unique("NPDES_VIOLATION_ID")
over = over.join(permits.select("NPDES_ID", "FACILITY_NAME", "ej", "area", "ptype"), on="NPDES_ID")

links = read(RAW / "npdes" / "NPDES_VIOLATION_ENFORCEMENTS.csv").filter(
    pl.col("NPDES_VIOLATION_ID").is_in(over["NPDES_VIOLATION_ID"].implode()))
acts = links.group_by("NPDES_VIOLATION_ID").agg(
    linked=pl.len() > 0,
    formal=pl.col("ACTIVITY_TYPE_DESC").is_in(["Administrative - Formal", "Judicial"]).any(),
    informal=(pl.col("ACTIVITY_TYPE_DESC") == "Administrative - Informal").any())
over = over.join(acts, on="NPDES_VIOLATION_ID", how="left").with_columns(
    pl.col("linked", "formal", "informal").fill_null(False),
    resolved=pl.col("RNC_RESOLUTION_DATE").is_not_null() & (pl.col("RNC_RESOLUTION_DATE") != ""),
    pct=pl.col("EXCEEDENCE_PCT").cast(pl.Float64, strict=False))

def wilson(k, n):
    if n == 0:
        return "n/a"
    p, z = k / n, 1.96
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{p:5.0%} ({c - h:.0%} to {c + h:.0%})"

def compare(label, df, flag):
    a, b = df.filter(pl.col("ej")), df.filter(~pl.col("ej"))
    print(f"  {label:44s} EJ {wilson(int(a[flag].sum()), a.height):22s} n={a.height:<5d} | other {wilson(int(b[flag].sum()), b.height):22s} n={b.height}")

full = over.filter(pl.col("d") <= WINDOW_END)
print(f"\nOver-limit results since 2010: {over.height:,} at {over['NPDES_ID'].n_unique()} permits; EJ share {over['ej'].mean():.0%}")
print(f"With a full year to follow up: {full.height:,}")
compare("with any action linked to it", full, "linked")
compare("with a formal action linked to it", full, "formal")
compare("with only an informal action", full.with_columns(only_inf=pl.col("informal") & ~pl.col("formal")), "only_inf")
for g, d in [("EJ", full.filter(pl.col("ej"))), ("other", full.filter(~pl.col("ej")))]:
    print(f"  how far over the limit, median, {g}: {d['pct'].median()}%")

pp = full.group_by("NPDES_ID", "FACILITY_NAME", "ej", "area").agg(
    results=pl.len(), linked_share=pl.col("linked").mean(), any_linked=pl.col("linked").any(),
    any_formal=pl.col("formal").any(), median_pct=pl.col("pct").median(),
    first=pl.col("d").min(), last=pl.col("d").max())
print(f"\nPer permit ({pp.height} permits with an over-limit result):")
compare("permits with any linked action", pp, "any_linked")
compare("permits with a formal linked action", pp, "any_formal")
with pl.Config(tbl_rows=40, fmt_str_lengths=40, tbl_width_chars=230, float_precision=2):
    print(pp.sort("ej", "results", descending=True))
print("\nWhat was over the limit (top parameters):")
with pl.Config(tbl_rows=10, fmt_str_lengths=50):
    print(full.group_by("PARAMETER_DESC", "ej").len().sort("len", descending=True).head(10))

over.select("NPDES_ID", "FACILITY_NAME", "ej", "area", "ptype", "NPDES_VIOLATION_ID", "d", "PARAMETER_DESC",
            "pct", "linked", "formal", "informal", "resolved").write_csv(OUT / "water_effluent_ej.csv")
