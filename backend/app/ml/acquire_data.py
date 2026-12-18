"""Reproducible acquisition script for the UCI AI4I 2020 Predictive Maintenance Dataset."""

from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

UCI_DATASET_URL = (
    "https://archive.ics.uci.edu/static/public/601/"
    "ai4i+2020+predictive+maintenance+dataset.zip"
)
DEFAULT_RAW_DIR = Path(__file__).resolve().parents[3] / "data" / "raw"
TARGET_CSV_NAME = "ai4i2020.csv"


def compute_sha256(file_path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_ai4i2020(output_dir: Path = DEFAULT_RAW_DIR, force: bool = False) -> Path:
    """Download and extract ai4i2020.csv from UCI if not already present."""
    output_dir.mkdir(parents=True, exist_ok=True)
    target_path = output_dir / TARGET_CSV_NAME

    if target_path.exists() and not force:
        return target_path

    with urllib.request.urlopen(UCI_DATASET_URL, timeout=30) as response:
        zip_bytes = response.read()

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        csv_members = [m for m in archive.namelist() if m.lower().endswith(".csv")]
        if not csv_members:
            raise RuntimeError("Downloaded UCI archive does not contain a CSV file.")
        with archive.open(csv_members[0]) as src, target_path.open("wb") as dst:
            dst.write(src.read())

    return target_path


if __name__ == "__main__":
    csv_path = download_ai4i2020()
    sha256 = compute_sha256(csv_path)
    print(f"Dataset path: {csv_path}")
    print(f"SHA-256: {sha256}")
