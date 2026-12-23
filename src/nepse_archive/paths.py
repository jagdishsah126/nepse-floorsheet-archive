"""Canonical filesystem locations for the archive.

Every module resolves data paths from the repository root derived from this
file's location, not from the process working directory. This keeps
``Floorsheet/`` and ``Summary/`` at their documented, stable paths while
making ``python -m nepse_archive.*`` safe to call from anywhere.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FLOORSHEET_DIR = REPO_ROOT / "Floorsheet"
SUMMARY_DIR = REPO_ROOT / "Summary"
REPORTS_DIR = REPO_ROOT / "Reports"
DOCS_DIR = REPO_ROOT / "docs"

__all__ = [
    "REPO_ROOT",
    "FLOORSHEET_DIR",
    "SUMMARY_DIR",
    "REPORTS_DIR",
    "DOCS_DIR",
]
