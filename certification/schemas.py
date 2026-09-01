"""Structural JSON Schema for certification artifacts (todo C4, D3).

The suite does not depend on the ``jsonschema`` package. Validation
is a structural walk of required keys and types. Schema documents
are also written under ``schemas/`` so a reviewer with
``jsonschema`` can re-validate independently.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple, Type

import datetime as _dt

from .constants import (
    CANONICAL_MANUAL_SHA256,
    IDENTITY,
    PINNED_QECTOR_VERSION,
    QECTOR_AUTHOR,
    QECTOR_DOI,
    QECTOR_LICENCE,
    QECTOR_ORCID,
    SUITE_NAME,
    SUITE_VERSION,
)
from .environment import proof_seed


def _common_header() -> Dict[str, Any]:
    return {
        "suite": SUITE_NAME,
        "suite_version": SUITE_VERSION,
        "doi": QECTOR_DOI,
        "license": QECTOR_LICENCE,
        "orcid": QECTOR_ORCID,
        "author": QECTOR_AUTHOR,
        "identity": identity_block(),
        "generated_at_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "proof_seed": proof_seed(),
    }

# Required top-level keys for every published JSON artifact.
REQUIRED_TOP: Mapping[str, type] = {
    "schema": str,
    "suite": str,
    "suite_version": str,
    "doi": str,
    "license": str,
    "orcid": str,
    "author": str,
    "generated_at_utc": str,
    "identity": dict,
}

SCHEMA_FILES = {
    "qector-theorem-cert-v1": "qector-theorem-cert-v1.json",
    "qector-claim-cert-v1.1": "qector-claim-cert-v1.1.json",
    "qector-master-cert-v1.1": "qector-master-cert-v1.1.json",
    "qector-claim-class-matrix-v1": "qector-claim-class-matrix-v1.json",
    "qector-combined-cert-v1": "qector-combined-cert-v1.json",
    "qector-combined-claim-cert-v1.1": "qector-combined-claim-cert-v1.1.json",
    "qector-math-cert-v1.0": "qector-math-cert-v1.0.json",
}


def identity_block() -> Dict[str, Any]:
    return dict(IDENTITY)


def validate_artifact(name: str, body: Any) -> List[str]:
    """Return structural errors. Empty list means the body is sound."""
    errors: List[str] = []
    if not isinstance(body, dict):
        return [f"{name}: top-level must be a dict, got {type(body).__name__}"]
    for key, kind in REQUIRED_TOP.items():
        if key not in body:
            errors.append(f"{name}: missing required key {key!r}")
            continue
        if not isinstance(body[key], kind):
            errors.append(
                f"{name}: key {key!r} must be {kind.__name__}, "
                f"got {type(body[key]).__name__}"
            )
    if body.get("doi") not in (None, QECTOR_DOI):
        errors.append(f"{name}: doi must equal {QECTOR_DOI}")
    if body.get("license") not in (None, QECTOR_LICENCE):
        errors.append(f"{name}: license must equal the canonical licence string")
    if body.get("orcid") not in (None, QECTOR_ORCID):
        errors.append(f"{name}: orcid must equal {QECTOR_ORCID}")
    ident = body.get("identity")
    if isinstance(ident, dict):
        for k in ("doi", "orcid", "license", "author"):
            if k not in ident:
                errors.append(f"{name}: identity.{k} missing")
    manual = body.get("manual") or body.get("reference_manual")
    if isinstance(manual, dict):
        if "canonical_sha256" not in manual:
            errors.append(f"{name}: manual.canonical_sha256 missing")
        observed = manual.get("observed_sha256")
        canonical = manual.get("canonical_sha256", CANONICAL_MANUAL_SHA256)
        if observed is not None and observed != canonical:
            errors.append(
                f"{name}: manual.observed_sha256 drifts from canonical "
                f"({str(observed)[:16]}... != {str(canonical)[:16]}...)"
            )
    return errors


def json_schema_document(schema_id: str) -> Dict[str, Any]:
    """Return a JSON Schema draft-07 document for ``schema_id``."""
    common_props = {
        "schema": {"type": "string"},
        "suite": {"type": "string"},
        "suite_version": {"type": "string"},
        "doi": {"type": "string"},
        "license": {"type": "string"},
        "orcid": {"type": "string"},
        "author": {"type": "string"},
        "generated_at_utc": {"type": "string"},
        "identity": {"type": "object"},
    }
    required = list(REQUIRED_TOP.keys())
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": schema_id,
        "title": schema_id,
        "type": "object",
        "required": required,
        "properties": common_props,
        "additionalProperties": True,
    }
