"""Unzip one dated copy of the raw data, so SQL file 02 can load it.

Usage: python src/unzip_raw_data.py data/raw/2026-12-29
"""
import gzip
import shutil
import sys
from pathlib import Path

for source in sorted(Path(sys.argv[1]).glob("*.csv.gz")):
    target = source.with_suffix("")
    with gzip.open(source, "rb") as packed, open(target, "wb") as plain:
        shutil.copyfileobj(packed, plain)
    print("Unzipped", target)
