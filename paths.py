"""Filesystem layout, resolved from the code location.

Nothing here hard-codes a drive letter: the project root is the directory that
contains ``run_analysis.py``, the default input directory is the ``dataset``
folder beside it, and outputs stay inside ``outputs/``.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT.parent / "dataset"
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "outputs"
REPORTS_DIR = PROJECT_ROOT / "reports"

MAIN_FILE = "hotel_bookings.csv"
AUX_FILE = "HotelCustomersDataset.xlsx"


def data_dir(explicit: str | Path | None = None) -> Path:
    return Path(explicit).resolve() if explicit else DEFAULT_DATA_DIR


def output_root(explicit: str | Path | None = None) -> Path:
    return Path(explicit).resolve() if explicit else DEFAULT_OUTPUT_ROOT


def mode_dir(mode: str, explicit_root: str | Path | None = None) -> Path:
    return output_root(explicit_root) / mode


def ensure_mode_dirs(mode: str, explicit_root: str | Path | None = None) -> dict[str, Path]:
    """Create ``tables/ audit/ figures/ reports/`` for one mode only."""

    base = mode_dir(mode, explicit_root)
    paths = {
        "base": base,
        "tables": base / "tables",
        "audit": base / "audit",
        "reports": base / "reports",
        "figures": base / "figures",
    }
    for key, path in paths.items():
        if key == "base":
            continue
        path.mkdir(parents=True, exist_ok=True)
    return paths
