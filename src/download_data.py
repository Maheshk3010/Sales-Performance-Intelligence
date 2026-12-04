"""Download the 8 Olist tables used here and verify each one (SHA-256 + row count).

The geolocation table (1M rows) is not needed and not downloaded.
Manual alternative: download "Brazilian E-Commerce Public Dataset by Olist" from Kaggle,
gzip each CSV, and place the files listed in config.FILES_SHA256 in data/raw/.
(Checksums are for the gzipped files; with the plain Kaggle CSVs, only the row counts are checked.)
"""

import hashlib
import urllib.request

import pandas as pd

from config import EXPECTED_ROWS, FILES_SHA256, MIRROR, RAW_DIR


def verify_rows(path) -> None:
    name = path.name.replace(".csv.gz", "").replace(".csv", "")
    n = len(pd.read_csv(path, usecols=[0]))
    if n != EXPECTED_ROWS[name]:
        raise ValueError(f"{path.name}: {n:,} rows, expected {EXPECTED_ROWS[name]:,}")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for fname, sha in FILES_SHA256.items():
        path = RAW_DIR / fname
        if not path.exists():
            print(f"Downloading {fname} ...")
            with urllib.request.urlopen(MIRROR + fname, timeout=300) as r:
                blob = r.read()
            got = hashlib.sha256(blob).hexdigest()
            if got != sha:
                raise ValueError(f"{fname}: checksum mismatch ({got})")
            path.write_bytes(blob)
        verify_rows(path)
    print(f"All {len(FILES_SHA256)} Olist tables present and verified.")


if __name__ == "__main__":
    main()
