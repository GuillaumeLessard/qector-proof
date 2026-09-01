"""Canonical identity and pins for the QECTOR proof suite.

Every path is derived from this file's location. Nothing here is a
machine-specific absolute path.
"""
from __future__ import annotations

from pathlib import Path

# Package root = parent of the ``certification`` package directory.
PROOF_ROOT: Path = Path(__file__).resolve().parent.parent

QECTOR_DOI = "https://doi.org/10.5281/zenodo.21941046"
QECTOR_DOI_SHORT = "10.5281/zenodo.21941046"
QECTOR_AUTHOR = "Guillaume Lessard / iD01t Productions"
QECTOR_ORCID = "0009-0000-3465-3753"
QECTOR_CONTACT = "admin@qector.store"
QECTOR_WEBSITE = "https://www.qector.store"
QECTOR_COMPANY = "iD01t Productions"
QECTOR_LICENCE = "Source-available (PolyForm Noncommercial 1.0.0)"
QECTOR_MANUAL = "QectorDecoder_v3_Reference_Manual_v1.0.0.pdf"

SUITE_VERSION = "1.2.1"
SUITE_NAME = "qector-proof-suite"
PINNED_QECTOR_VERSION = "1.0.0"

# SHA-256 of the PDF that ships in this package (bytes on disk).
# Canonical hash is the Zenodo deposit (DOI 10.5281/zenodo.21941046) with
# LF line endings (2206237 bytes). The former CRLF-variant hash
# 962c04a2... is retained as an alias and normalizes to the same content;
# both hashes are documented in the provenance (A4 dual-track reconciliation).
CANONICAL_MANUAL_SHA256 = (
    "ebb77e6462b1fd8672e5f5a61cf381e184dab6073f7590b85427a1d0e3382ddc"
)
# Alias for the historical CRLF carriage (2207853 bytes, same content, LF-normalized):
_ALIAS_CRLF_SHA256 = "962c04a27ed181863b3e323b1fe433d770cc42db0dbfbc9ff8b8ec143bc4794d"
ADVERTISED_ZENODO_SHA256 = CANONICAL_MANUAL_SHA256

REFERENCE_MANUAL_PATH: Path = PROOF_ROOT / QECTOR_MANUAL

# Default seed for property-based tests (C8). Overridable via
# QECTOR_PROOF_SEED. Recorded in every artifact.
DEFAULT_PROOF_SEED = 20260829

# SparseBlossom near-optimality floor (C6). Historically every
# audited small code in this suite scored 1.0; 0.99 is a 1% slack
# against degeneracy-induced weight ties, not a performance claim.
DEFAULT_MIN_FRACTION = 0.99

# Identity block embedded in every JSON artifact (D3).
IDENTITY = {
    "doi": QECTOR_DOI,
    "doi_short": QECTOR_DOI_SHORT,
    "author": QECTOR_AUTHOR,
    "orcid": QECTOR_ORCID,
    "license": QECTOR_LICENCE,
    "company": QECTOR_COMPANY,
    "contact": QECTOR_CONTACT,
    "website": QECTOR_WEBSITE,
    "manual_filename": QECTOR_MANUAL,
    "manual_canonical_sha256": CANONICAL_MANUAL_SHA256,
    "suite": SUITE_NAME,
    "suite_version": SUITE_VERSION,
    "iut_package": "qector-decoder-v3",
    "iut_pinned_version": PINNED_QECTOR_VERSION,
}
