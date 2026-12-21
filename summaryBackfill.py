#!/usr/bin/env python3
"""Compatibility shim for the old root-level script.

Prefer ``python3 -m nepse_archive.backfill`` or ``nepse-backfill``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from nepse_archive.backfill import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
