"""Runtime environment capture (todo C3, C8).

Records wheel digest, git commit of the suite (if any), exact
interpreter and numpy versions, CPU model, and CUDA/OpenCL
presence. Never embeds a reviewer-hostile absolute home path in
the published artifact: module paths are reduced to the file name
plus a SHA-256 of the bytes.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .constants import (
    DEFAULT_PROOF_SEED,
    PINNED_QECTOR_VERSION,
    PROOF_ROOT,
)


def proof_seed() -> int:
    raw = os.environ.get("QECTOR_PROOF_SEED", "").strip()
    if not raw:
        return DEFAULT_PROOF_SEED
    try:
        return int(raw)
    except ValueError:
        return DEFAULT_PROOF_SEED


def _sha256_file(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _git_commit() -> Optional[str]:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(PROOF_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    commit = (proc.stdout or "").strip()
    return commit or None


def _cpu_model() -> str:
    ident = os.environ.get("PROCESSOR_IDENTIFIER", "").strip()
    if ident:
        return ident
    proc = platform.processor() or ""
    if proc.strip():
        return proc.strip()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        try:
            for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[-1].strip()
        except OSError:
            pass
    return platform.machine()


def _numpy_version() -> Optional[str]:
    try:
        import numpy as np  # type: ignore
    except ImportError:
        return None
    return str(getattr(np, "__version__", None))


def _iut_snapshot() -> Dict[str, Any]:
    snap: Dict[str, Any] = {
        "package": "qector-decoder-v3",
        "pinned_version": PINNED_QECTOR_VERSION,
        "importable": False,
        "observed_version": None,
        "extension_sha256": None,
        "extension_name": None,
    }
    try:
        import qector_decoder_v3 as q  # type: ignore
    except ImportError:
        return snap
    snap["importable"] = True
    snap["observed_version"] = getattr(q, "__version__", None)
    module_file = getattr(q, "__file__", None)
    if module_file:
        pkg = Path(module_file).resolve().parent
        candidates = sorted(pkg.glob("*.pyd")) + sorted(pkg.glob("*.so"))
        if not candidates:
            # Pure-Python fallback: hash the package __init__.
            init = pkg / "__init__.py"
            if init.is_file():
                candidates = [init]
        if candidates:
            target = candidates[0]
            snap["extension_name"] = target.name
            snap["extension_sha256"] = _sha256_file(target)
    try:
        import importlib.metadata as _md
    except ImportError:
        snap["distribution_version"] = None
        snap["distribution_match"] = False
    else:
        try:
            dist = _md.distribution("qector-decoder-v3")
            snap["distribution_version"] = dist.version
            snap["distribution_match"] = dist.version == PINNED_QECTOR_VERSION
        except _md.PackageNotFoundError:
            snap["distribution_version"] = None
            snap["distribution_match"] = False
    return snap


def _cuda_available() -> Optional[bool]:
    try:
        import qector_decoder_v3 as q  # type: ignore
    except ImportError:
        return None
    probe = getattr(q, "cuda_is_available", None)
    if callable(probe):
        try:
            return bool(probe())
        except (RuntimeError, OSError, AttributeError):
            return False
    cls = getattr(q, "CUDABatchDecoder", None)
    if cls is not None and hasattr(cls, "is_available"):
        try:
            return bool(cls.is_available())
        except (RuntimeError, OSError, AttributeError):
            return False
    return None


def _opencl_available() -> Optional[bool]:
    try:
        import qector_decoder_v3 as q  # type: ignore
    except ImportError:
        return None
    probe = getattr(q, "opencl_is_available", None)
    if callable(probe):
        try:
            return bool(probe())
        except (RuntimeError, OSError, AttributeError):
            return False
    cls = getattr(q, "OpenCLBatchDecoder", None)
    if cls is not None and hasattr(cls, "is_available"):
        try:
            return bool(cls.is_available())
        except (RuntimeError, OSError, AttributeError):
            return False
    return None


def capture_environment() -> Dict[str, Any]:
    """Full environment block for every certification artifact."""
    return {
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "architecture": platform.architecture()[0],
        "cpu_model": _cpu_model(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "executable_name": Path(sys.executable).name,
        "numpy": _numpy_version(),
        "proof_seed": proof_seed(),
        "git_commit": _git_commit(),
        "iut": _iut_snapshot(),
        "hardware": {
            "cuda_available": _cuda_available(),
            "opencl_available": _opencl_available(),
        },
        "captured_at_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
