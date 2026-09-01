"""Certification engine: banner, artifacts, output directory.

Cross-platform: ``pathlib.Path`` only, UTF-8 with ASCII fallback,
no machine-specific paths. Output directory is
``QECTOR_PROOF_OUTPUT_DIR`` or ``<package>/proof_artifacts``.
"""
from __future__ import annotations

import datetime as _dt
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .constants import (
    CANONICAL_MANUAL_SHA256,
    ADVERTISED_ZENODO_SHA256,
    IDENTITY,
    PINNED_QECTOR_VERSION,
    PROOF_ROOT,
    QECTOR_AUTHOR,
    QECTOR_CONTACT,
    QECTOR_DOI,
    QECTOR_LICENCE,
    QECTOR_MANUAL,
    QECTOR_ORCID,
    QECTOR_WEBSITE,
    REFERENCE_MANUAL_PATH,
    SUITE_NAME,
    SUITE_VERSION,
)
from .environment import capture_environment, proof_seed
from .schemas import identity_block, validate_artifact
from .sidecar import sha256_file, write_json_with_sidecar


# ---------------------------------------------------------------------------
# ANSI colour tokens (degrade on non-TTY / legacy consoles)
# ---------------------------------------------------------------------------
class C:
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    BLUE = "\033[94m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

    @classmethod
    def disable(cls) -> None:
        cls.CYAN = cls.MAGENTA = cls.BLUE = cls.GREEN = cls.YELLOW = \
            cls.RED = cls.BOLD = cls.DIM = cls.RESET = ""


def _can_unicode() -> bool:
    enc = sys.stdout.encoding or "utf-8"
    try:
        "┌─✔".encode(enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _enable_utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError, AttributeError):
            pass


_enable_utf8_stdout()
USE_UNICODE = _can_unicode()
SYM_OK = "✔ PASS" if USE_UNICODE else "[OK]"
SYM_FAIL = "✘ FAIL" if USE_UNICODE else "[FAIL]"
SYM_WARN = "▲ WARN" if USE_UNICODE else "[WARN]"
SYM_BULLET = "•" if USE_UNICODE else "*"
BOX_TL = "┌" if USE_UNICODE else "+"
BOX_TR = "┐" if USE_UNICODE else "+"
BOX_BL = "└" if USE_UNICODE else "+"
BOX_BR = "┘" if USE_UNICODE else "+"
BOX_H = "─" if USE_UNICODE else "-"
BOX_V = "│" if USE_UNICODE else "|"

_BANNER_LINES = [
    "  ██████╗  ███████╗ ██████╗ ████████╗ ██████╗  ██████╗ ",
    " ██╔═══██╗ ██╔════╝██╔════╝ ╚══██╔══╝██╔═══██╗██╔══██╗",
    " ██║   ██║ █████╗  ██║         ██║   ██║   ██║██████╔╝",
    " ██║▄▄ ██║ ██╔══╝  ██║         ██║   ██║   ██║██╔══██╗",
    " ╚██████╔╝ ███████╗╚██████╗    ██║   ╚██████╔╝██║  ██║",
    "  ╚══▀▀═╝ ╚══════╝ ╚═════╝    ╚═╝    ╚═════╝ ╚═╝  ╚═╝",
]


def banner(quiet: bool = False) -> str:
    if quiet or not USE_UNICODE:
        return (
            f"{C.BOLD}QECTOR{C.RESET} Decoder v3 "
            f"{C.DIM}v{SUITE_VERSION} / backend v{PINNED_QECTOR_VERSION}{C.RESET}"
        )
    art = "\n".join(f"{C.CYAN}{C.BOLD}{ln}" for ln in _BANNER_LINES)
    return (
        f"{art}\n"
        f"{C.MAGENTA}      Certified Proof Suite "
        f"{C.DIM}v{SUITE_VERSION} / backend v{PINNED_QECTOR_VERSION}{C.RESET}\n"
    )


def _ansi_len(text: str) -> int:
    import re as _re
    return len(_re.sub(r"\033\[[0-9;]*m", "", text))


def _box_width(default: int = 78) -> int:
    try:
        import shutil
        cols = shutil.get_terminal_size(fallback=(80, 24)).columns
        # reserve 2 for borders + 2 margin
        max_w = max(50, cols - 4)
        return min(default, max_w)
    except Exception:
        return default


def _truncate_ansi(line: str, max_visible: int) -> str:
    import re as _re
    plain = _re.sub(r"\033\[[0-9;]*m", "", line)
    if len(plain) <= max_visible:
        return line
    # keep ANSI prefix for bold label if present
    # simple: truncate plain and rebuild without inner ANSI (acceptable for overflow)
    truncated_plain = plain[: max_visible - 3] + "..."
    # preserve leading bold if original had it
    if line.startswith(C.BOLD):
        return f"{C.BOLD}{truncated_plain}{C.RESET}"
    return truncated_plain


def draw_box(title: str, lines: List[str], width: int = 72,
             color: str = "") -> str:
    color = color or C.CYAN
    # adapt to terminal if caller used default
    if width == 72:
        width = _box_width(72)
    if not USE_UNICODE:
        h, v, tl, tr, bl, br = "-", "|", "+", "+", "+", "+"
    else:
        h, v = BOX_H, BOX_V
        tl, tr, bl, br = BOX_TL, BOX_TR, BOX_BL, BOX_BR
    # exact width: total visible width = width + 2 (borders)
    fill = max(0, width - _ansi_len(title) - 3)
    top = f"{tl}{h} {C.BOLD}{title}{C.RESET} " + h * fill + tr
    bot = bl + h * width + br
    body = []
    for line in lines:
        # truncate if line too long for interior
        max_inner = width - 2
        if _ansi_len(line) > max_inner:
            line = _truncate_ansi(line, max_inner)
        inner_len = _ansi_len(line)
        pad_len = max(0, width - inner_len - 2)
        pad = " " * pad_len
        body.append(f"{color}{v}{C.RESET} {line}{pad} {color}{v}{C.RESET}")
    return f"{color}{top}{C.RESET}\n" + "\n".join(body) + f"\n{color}{bot}{C.RESET}"


def identify(extra: Optional[List[str]] = None) -> str:
    w = 82  # fixed wider to show full SHA256 - user requested wider box to see all info
    # Full SHA display - wider box ensures all 64 hex chars visible (user requested wider)
    sha = CANONICAL_MANUAL_SHA256
    sha_display = sha
    lines = [
        f"{C.BOLD}DOI:{C.RESET}            {QECTOR_DOI}",
        f"{C.BOLD}Manual:{C.RESET}         {QECTOR_MANUAL} (v1.0.0)",
        f"{C.BOLD}Manual SHA256:{C.RESET}  {sha_display}",
        f"{C.BOLD}Author:{C.RESET}         {QECTOR_AUTHOR}",
        f"{C.BOLD}ORCID:{C.RESET}          {QECTOR_ORCID}",
        f"{C.BOLD}Suite:{C.RESET}          {SUITE_NAME} v{SUITE_VERSION}",
        f"{C.BOLD}Backend:{C.RESET}        qector-decoder-v3=={PINNED_QECTOR_VERSION}",
        f"{C.BOLD}Licence:{C.RESET}        {QECTOR_LICENCE}",
    ]
    if extra:
        lines.extend(extra)
    return draw_box("QECTOR CERTIFIED PROOF - IDENTIFICATION", lines,
                    width=w, color=C.CYAN)


def output_dir_for() -> Path:
    """Artifact directory. Honours ``QECTOR_PROOF_OUTPUT_DIR``."""
    override = os.environ.get("QECTOR_PROOF_OUTPUT_DIR", "").strip()
    if override:
        out = Path(override)
        if not out.is_absolute():
            out = (PROOF_ROOT / out).resolve()
    else:
        out = (PROOF_ROOT / "proof_artifacts").resolve()
    out.mkdir(parents=True, exist_ok=True)
    return out


# Back-compat alias used by inlined test classes.
_output_dir_for = output_dir_for


def manual_digest() -> Optional[str]:
    if not REFERENCE_MANUAL_PATH.is_file():
        return None
    try:
        return sha256_file(REFERENCE_MANUAL_PATH)
    except OSError:
        return None


class CertificationArtifact:
    """One theorem / claim-class certification record."""

    def __init__(
        self,
        theorem_number: int,
        theorem_title: str,
        manual_section: str,
        theorem_statement: str,
        decoder_family: str,
        evidence_anchor: str,
        iut_version: Optional[str] = None,
        claim_class: str = "",
        claim_boundary: str = "",
    ) -> None:
        self.theorem_number = theorem_number
        self.theorem_title = theorem_title
        self.manual_section = manual_section
        self.theorem_statement = theorem_statement
        self.decoder_family = decoder_family
        self.evidence_anchor = evidence_anchor
        self.iut_version = iut_version
        self.claim_class = claim_class
        self.claim_boundary = claim_boundary
        self.results: List[Dict[str, Any]] = []
        self.started_at = _dt.datetime.now(_dt.timezone.utc).isoformat()
        self.finished_at: Optional[str] = None
        self.environment = capture_environment()
        self.manual_sha256 = manual_digest()
        self.manual_path = QECTOR_MANUAL if REFERENCE_MANUAL_PATH.is_file() else None
        self.manual_drift = (
            self.manual_sha256 != CANONICAL_MANUAL_SHA256
            if self.manual_sha256 else None
        )
        self.proof_seed = proof_seed()
        self.validation_errors: List[str] = []

    def record(self, test_name: str, passed: bool, note: str = "") -> None:
        self.results.append({
            "test": test_name,
            "passed": bool(passed),
            "note": note,
        })

    def summary(self) -> Dict[str, Any]:
        passed = sum(1 for r in self.results if r["passed"])
        failed = sum(1 for r in self.results if not r["passed"])
        return {
            "tests_run": len(self.results),
            "passed": passed,
            "failed": failed,
            "success": failed == 0 and len(self.results) > 0,
        }

    def write(self, out_dir: Path) -> Path:
        out_dir = Path(out_dir)
        if not out_dir.is_absolute():
            out_dir = (PROOF_ROOT / out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        self.finished_at = _dt.datetime.now(_dt.timezone.utc).isoformat()
        now = self.finished_at
        body: Dict[str, Any] = {
            "schema": (
                "qector-claim-cert-v1.1" if self.claim_class
                else "qector-theorem-cert-v1"
            ),
            "suite": SUITE_NAME,
            "suite_version": SUITE_VERSION,
            "doi": QECTOR_DOI,
            "license": QECTOR_LICENCE,
            "orcid": QECTOR_ORCID,
            "author": QECTOR_AUTHOR,
            "identity": identity_block(),
            "generated_at_utc": now,
            "proof_seed": self.proof_seed,
            "theorem": {
                "number": self.theorem_number,
                "title": self.theorem_title,
                "manual_section": self.manual_section,
                "statement": self.theorem_statement,
                "decoder_family": self.decoder_family,
                "evidence_anchor": self.evidence_anchor,
            },
            "reference_manual": {
                "filename": QECTOR_MANUAL,
                "canonical_sha256": CANONICAL_MANUAL_SHA256,
                "advertised_zenodo_sha256": ADVERTISED_ZENODO_SHA256,
                "observed_sha256": self.manual_sha256,
                "drift_from_canonical": self.manual_drift,
                "present": self.manual_sha256 is not None,
            },
            "manual": {
                "filename": QECTOR_MANUAL,
                "canonical_sha256": CANONICAL_MANUAL_SHA256,
                "observed_sha256": self.manual_sha256,
            },
            "iut": {
                "package": "qector-decoder-v3",
                "pinned_version": PINNED_QECTOR_VERSION,
                "observed_version": self.iut_version,
                "version_match": (
                    self.iut_version == PINNED_QECTOR_VERSION
                    if self.iut_version else False
                ),
            },
            "environment": self.environment,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "results": self.results,
            "summary": self.summary(),
            "claim_class": self.claim_class or "",
            "claim_boundary": self.claim_boundary or (
                "Theorem statement per Reference Manual section header"
            ),
        }
        json_path = out_dir / f"certified_theorem_{self.theorem_number:02d}.json"
        self.validation_errors = validate_artifact(json_path.name, body)
        if self.validation_errors:
            body["_validation_errors"] = list(self.validation_errors)
        write_json_with_sidecar(json_path, body)
        return json_path


def try_iut_version() -> Optional[str]:
    try:
        import qector_decoder_v3 as q  # type: ignore
    except ImportError:
        return None
    return getattr(q, "__version__", None)


def announce(theorem_number: int, theorem_title: str) -> None:
    sys.stdout.write(
        f"{C.CYAN}{C.BOLD}QECTOR Proof Theorem {theorem_number:02d}{C.RESET} "
        f"{C.DIM}-{C.RESET} {theorem_title}\n"
    )
    sys.stdout.flush()
