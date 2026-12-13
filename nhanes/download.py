"""Download NHANES 1999-2018 survey files and public-use linked mortality files.

Using these data means accepting the CDC data use agreement:
https://www.cdc.gov/nchs/policy/data-user-agreement.html
"""
import shutil
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "nhanes"
CYCLES = [(1999, ""), (2001, "_B"), (2003, "_C"), (2005, "_D"), (2007, "_E"),
          (2009, "_F"), (2011, "_G"), (2013, "_H"), (2015, "_I"), (2017, "_J")]
COMPONENTS = ["DEMO", "DIQ", "BMX", "BPX", "SMQ", "MCQ", "BPQ", "TCHOL", "GHB"]
# Early laboratory files have older names.
OLD_NAMES = {("TCHOL", ""): "LAB13", ("TCHOL", "_B"): "L13_B", ("TCHOL", "_C"): "L13_C",
             ("GHB", ""): "LAB10", ("GHB", "_B"): "L10_B", ("GHB", "_C"): "L10_C"}
SURVEY = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{name}.xpt"
MORT = ("https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/"
        "NHANES_{a}_{b}_MORT_2019_PUBLIC.dat")


def fetch(url, path):
    if path.exists():
        return
    partial = path.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=120) as response, open(partial, "wb") as f:
        shutil.copyfileobj(response, f)
    partial.rename(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for year, suffix in CYCLES:
        for component in COMPONENTS:
            name = OLD_NAMES.get((component, suffix), component + suffix)
            fetch(SURVEY.format(year=year, name=name), OUT / f"{year}_{component}.xpt")
        fetch(MORT.format(a=year, b=year + 1), OUT / f"{year}_MORT.dat")
        print(year, "done", flush=True)


if __name__ == "__main__":
    main()
