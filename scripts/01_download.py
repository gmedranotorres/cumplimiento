"""Download the public data this project uses into data/raw. Files already there are skipped."""

import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ECHO = "https://echo.epa.gov/files/echodownloads/"
EJ_FILE = RAW / "Chicago-EJ-Index-Values_2023.10.04.xlsx"
EJ_PAGE = "https://www.chicago.gov/city/en/depts/env/supp_info/cumulative-impact-assessment.html"

# (folder, a file that shows it is done, zip address)
ZIPS = [
    ("echo", "ECHO_EXPORTER.csv", ECHO + "echo_exporter.zip"),
    ("icis-air", "ICIS-AIR_VIOLATION_HISTORY.csv", ECHO + "ICIS-AIR_downloads.zip"),
    ("rcra", "RCRA_VIOLATIONS.csv", ECHO + "rcra_downloads.zip"),
    ("npdes", "NPDES_QNCR_HISTORY.csv", ECHO + "npdes_downloads.zip"),
    ("tracts", "tl_2020_17_tract.shp", "https://www2.census.gov/geo/tiger/TIGER2020/TRACT/tl_2020_17_tract.zip"),
]
FILES = [
    ("community_areas.geojson", "https://data.cityofchicago.org/resource/igwz-8jzy.geojson"),
    ("naics_2022_codes.xlsx", "https://www.census.gov/naics/2022NAICS/2-6%20digit_2022_Codes.xlsx"),
]
# Kept zipped: 3 GB that unpacks to 16.8 GB. 08_effluent.py reads only Chicago's rows from it.
ZIPPED = [
    ("npdes-eff/npdes_eff_downloads.zip", ECHO + "npdes_eff_downloads.zip"),
]


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "cumplimiento-data-download"})
    with urllib.request.urlopen(request) as response:
        return response.read()


def main() -> None:
    for folder, marker, url in ZIPS:
        target = RAW / folder
        if (target / marker).exists():
            print(f"have {folder}/")
            continue
        print(f"downloading {url} ...")
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(fetch(url))) as z:
            for member in z.infolist():
                name = Path(member.filename).name  # keep files flat, never outside the folder
                if member.is_dir() or not name:
                    continue
                with z.open(member) as src, open(target / name, "wb") as dst:
                    shutil.copyfileobj(src, dst)

    for name, url in ZIPPED:
        target = RAW / name
        if target.exists():
            print(f"have {name}")
            continue
        print(f"downloading {url} (large) ...")
        target.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers={"User-Agent": "cumplimiento-data-download"})
        with urllib.request.urlopen(request) as response, open(target, "wb") as dst:
            shutil.copyfileobj(response, dst, length=1 << 20)

    for name, url in FILES:
        if (RAW / name).exists():
            print(f"have {name}")
            continue
        print(f"downloading {url} ...")
        (RAW / name).write_bytes(fetch(url))

    if EJ_FILE.exists():
        print(f"have {EJ_FILE.name}")
    else:
        print(f"\nOne file needs a browser: the city's site blocks scripted downloads.\n"
              f"Open {EJ_PAGE}\nclick \"Chicago EJ Index Values\" and save it as\n{EJ_FILE}")


if __name__ == "__main__":
    main()
