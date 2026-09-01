"""Nox sessions for the split QECTOR proof suite."""
from __future__ import annotations

import nox

nox.options.default_venv_backend = "virtualenv"
nox.options.sessions = ["checks"]

PYTHONS = ["3.12"]


@nox.session(python=PYTHONS)
def tests(session: nox.Session) -> None:
    session.install("-r", "requirements.txt")
    session.run("python", "qector_proof_suite.py")


@nox.session(python=PYTHONS)
def syntax(session: nox.Session) -> None:
    session.run(
        "python", "-m", "compileall", "-q",
        "certification", "math_proofs", "theorems_v10", "claims_v11",
        "qector_proof_suite.py", "conftest.py", "noxfile.py",
    )


@nox.session(python=PYTHONS)
def checks(session: nox.Session) -> None:
    session.notify("syntax")
    session.notify("tests")
