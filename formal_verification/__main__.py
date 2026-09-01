"""formal_verification.__main__ — entry point for `python -m formal_verification`.

Subcommand dispatch (cross-platform, no hardcoded paths):

    python -m formal_verification                    # default: help
    python -m formal_verification hashes --print     # JSON to stdout
    python -m formal_verification hashes --write     # update bridge JSONs
    python -m formal_verification hashes --help      # full argparse help
    python -m formal_verification --help

The `hashes` subcommand is the same code as
`python -m formal_verification.proof_hashes`; it is just a friendlier
invocation for users who do not want to type the submodule name.

The console script `qector-proof-hashes` (registered in
`pyproject.toml`) is the recommended way to invoke from any CWD
after `pip install -e .`.
"""
from __future__ import annotations

import argparse
import sys
from typing import List, Optional


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m formal_verification",
        description=(
            "QECTOR formal-verification utilities.  Currently exposes "
            "one subcommand: `hashes`, which records the source "
            "SHA-256 of the Lean / Coq / Isabelle proof-assistant "
            "artifacts next to the corresponding bridge JSONs (D1->D2 "
            "discipline, no fake compiled hashes)."
        ),
    )
    sub = p.add_subparsers(dest="cmd")

    h = sub.add_parser(
        "hashes",
        help="Compute / wire proof-assistant artifact hashes (see "
             "`proof_hashes.py` for full docs).",
    )
    h.add_argument("--root", type=str, default=None,
                   help="QECTOR repo root.  Default: auto-detect.")
    h.add_argument("--key", action="append",
                   choices=["lean", "coq", "isabelle"], default=None,
                   help="Restrict to one or more keys.  Default: all.")
    g = h.add_mutually_exclusive_group()
    g.add_argument("--print", action="store_true",
                   help="Print JSON to stdout (default).")
    g.add_argument("--write", action="store_true",
                   help="Update each bridge JSON in place.")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd is None or args.cmd == "hashes":
        # Lazy import so the package's `__init__.py` does not pay
        # any cost for users who only want to import formal_verification
        # as a library.
        from .proof_hashes import main as hashes_main
        # Re-stitch the argv to drop the optional "hashes" subcommand.
        if args.cmd == "hashes":
            tail = []
            if args.root is not None:
                tail += ["--root", args.root]
            if args.key is not None:
                for k in args.key:
                    tail += ["--key", k]
            if args.print:
                tail += ["--print"]
            if args.write:
                tail += ["--write"]
            return hashes_main(tail)
        # No subcommand given: show help.
        _build_parser().print_help()
        return 0
    # Future subcommands go here.
    return 0


if __name__ == "__main__":
    sys.exit(main())
