"""Pytest configuration for the split proof suite.

Adds the package root to ``sys.path`` so ``import certification``
works when pytest is invoked from any working directory. Markers
are declared in ``pyproject.toml``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

os.environ.setdefault("QECTOR_SILENT", "1")
