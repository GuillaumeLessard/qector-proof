"""On-disk SHA-256 sidecars (todo A4, C10).

Policy (unified): write the JSON bytes, then hash ``read_bytes()``,
then write ``<name>.sha256`` in GNU ``sha256sum`` format:

    <hexdigest>  <filename>\\n

A reviewer on Linux/macOS runs ``sha256sum -c FILE.sha256``.
A reviewer on Windows runs ``Get-FileHash FILE -Algorithm SHA256``.
Both must agree with the sidecar. ``main()`` re-checks every
sidecar before exiting (C10).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


def dumps(body: Any) -> str:
    # Deterministic ordering (D6): sort_keys=True, ensure_ascii=True for universal cross-platform bytes
    return json.dumps(body, indent=2, ensure_ascii=True, sort_keys=True)


def write_json_with_sidecar(path: Path, body: Any) -> str:
    """Write ``body`` as UTF-8 JSON, hash the on-disk bytes, write sidecar.

    Returns the hex digest. Never hashes the in-memory string.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(body), encoding="utf-8", newline="\n")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    sidecar = path.with_suffix(path.suffix + ".sha256")
    sidecar.write_text(f"{digest}  {path.name}\n", encoding="utf-8", newline="\n")
    return digest


def verify_sidecars(out_dir: Path) -> List[Tuple[str, str, str]]:
    """Re-hash every ``*.json`` in ``out_dir`` and compare to its sidecar.

    Returns a list of ``(filename, expected, observed)`` mismatches.
    A missing sidecar is a mismatch with expected ``<missing>``.
    """
    failures: List[Tuple[str, str, str]] = []
    out_dir = Path(out_dir)
    if not out_dir.is_dir():
        return failures
    for json_path in sorted(out_dir.glob("*.json")):
        sidecar = json_path.with_suffix(json_path.suffix + ".sha256")
        observed = hashlib.sha256(json_path.read_bytes()).hexdigest()
        if not sidecar.is_file():
            failures.append((json_path.name, "<missing>", observed))
            continue
        try:
            expected = sidecar.read_text(encoding="utf-8").split()[0].strip()
        except (OSError, IndexError):
            failures.append((json_path.name, "<unreadable>", observed))
            continue
        if expected.lower() != observed.lower():
            failures.append((json_path.name, expected, observed))
    return failures


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate_slsa_provenance(
    out_dir: Path,
    master_cert_path: Path,
    wheel_hash: str = "",
    manual_hash: str = "",
    suite_version: str = "1.2.1",
) -> Path:
    """Generate SLSA-style in-toto provenance attestation statement (todo A5)."""
    import datetime as _dt
    import os as _os
    out_dir = Path(out_dir)
    master_cert_path = Path(master_cert_path)
    cert_digest = sha256_file(master_cert_path) if master_cert_path.is_file() else ""
    _epoch = _os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    try:
        now = _dt.datetime.fromtimestamp(int(_epoch), tz=_dt.timezone.utc).isoformat() if _epoch else _dt.datetime.now(_dt.timezone.utc).isoformat()
    except (ValueError, OSError):
        now = _dt.datetime.now(_dt.timezone.utc).isoformat()

    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": master_cert_path.name,
                "digest": {"sha256": cert_digest},
            }
        ],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "https://www.qector.store/proof-suite/v1",
                "externalParameters": {
                    "suite": "qector-proof-suite",
                    "suite_version": suite_version,
                },
                "resolvedDependencies": [
                    {
                        "uri": "pkg:pypi/qector-decoder-v3@1.0.0",
                        "digest": {"sha256": wheel_hash},
                    },
                    {
                        "uri": "file:QectorDecoder_v3_Reference_Manual_v1.0.0.pdf",
                        "digest": {"sha256": manual_hash},
                    },
                ],
            },
            "runDetails": {
                "builder": {
                    "id": "https://github.com/qector-proof-suite/runner",
                },
                "metadata": {
                    "invocationId": cert_digest[:16],
                    "startedOn": now,
                    "finishedOn": now,
                },
            },
        },
    }
    prov_path = out_dir / "certified_master_proof.provenance.json"
    write_json_with_sidecar(prov_path, statement)
    return prov_path

