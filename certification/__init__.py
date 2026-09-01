"""Certification engine public surface.

Test modules import from here so a later split of internals does
not break ``from certification import CertificationArtifact``.
"""
from __future__ import annotations

from .constants import (
    ADVERTISED_ZENODO_SHA256,
    CANONICAL_MANUAL_SHA256,
    DEFAULT_MIN_FRACTION,
    DEFAULT_PROOF_SEED,
    IDENTITY,
    PINNED_QECTOR_VERSION,
    PROOF_ROOT,
    QECTOR_AUTHOR,
    QECTOR_COMPANY,
    QECTOR_CONTACT,
    QECTOR_DOI,
    QECTOR_DOI_SHORT,
    QECTOR_LICENCE,
    QECTOR_MANUAL,
    QECTOR_ORCID,
    QECTOR_WEBSITE,
    REFERENCE_MANUAL_PATH,
    SUITE_NAME,
    SUITE_VERSION,
)
from .engine import (
    C,
    CertificationArtifact,
    _output_dir_for,
    announce,
    banner,
    draw_box,
    identify,
    manual_digest,
    output_dir_for,
    try_iut_version,
)
from .environment import capture_environment, proof_seed
from .schemas import identity_block, validate_artifact
from .sidecar import generate_slsa_provenance, verify_sidecars, write_json_with_sidecar
from .wording import BANNED_NOTE_PHRASES, assert_notes_safe, lint_notes

__all__ = [
    "ADVERTISED_ZENODO_SHA256",
    "BANNED_NOTE_PHRASES",
    "C",
    "CANONICAL_MANUAL_SHA256",
    "CertificationArtifact",
    "DEFAULT_MIN_FRACTION",
    "DEFAULT_PROOF_SEED",
    "IDENTITY",
    "PINNED_QECTOR_VERSION",
    "PROOF_ROOT",
    "QECTOR_AUTHOR",
    "QECTOR_COMPANY",
    "QECTOR_CONTACT",
    "QECTOR_DOI",
    "QECTOR_DOI_SHORT",
    "QECTOR_LICENCE",
    "QECTOR_MANUAL",
    "QECTOR_ORCID",
    "QECTOR_WEBSITE",
    "REFERENCE_MANUAL_PATH",
    "SUITE_NAME",
    "SUITE_VERSION",
    "_output_dir_for",
    "announce",
    "assert_notes_safe",
    "banner",
    "capture_environment",
    "draw_box",
    "generate_slsa_provenance",
    "identify",
    "identity_block",
    "lint_notes",
    "manual_digest",
    "output_dir_for",
    "proof_seed",
    "try_iut_version",
    "validate_artifact",
    "verify_sidecars",
    "write_json_with_sidecar",
]
