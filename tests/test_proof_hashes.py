"""Smoke tests for formal_verification.proof_hashes.

Cross-platform, no hardcoded paths: tests use only `formal_verification`'s
own machinery plus `tempfile` / `Path`.  The repo root is auto-detected.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path, PurePosixPath


from formal_verification.proof_hashes import (
    ARTIFACT_TABLE,
    BRIDGE_SCHEMA_VERSION,
    CANONICAL_KEYS,
    build_artifact_record,
    find_repo_root,
    sha256_bytes,
    sha256_file,
    summary,
)


# ----------------------------------------------------------------------
# 1.  SHA-256 helpers
# ----------------------------------------------------------------------

class TestSha256(unittest.TestCase):
    def test_empty_buffer_is_well_known(self):
        # SHA-256 of empty input (RFC reference vector).
        self.assertEqual(
            sha256_bytes(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        )

    def test_known_buffer(self):
        # SHA-256 of "abc" (RFC reference vector).
        self.assertEqual(
            sha256_bytes(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_sha256_file_matches_buffer(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"qector proof suite v1.2.0\n")
            path = Path(f.name)
        try:
            self.assertEqual(
                sha256_file(path),
                sha256_bytes(b"qector proof suite v1.2.0\n"),
            )
        finally:
            path.unlink(missing_ok=True)

    def test_sha256_file_missing_raises(self):
        bogus = Path("Z:/this/path/does/not/exist/zzz_zzz.txt")
        with self.assertRaises(FileNotFoundError):
            sha256_file(bogus)


# ----------------------------------------------------------------------
# 2.  Repo-root detection
# ----------------------------------------------------------------------

class TestFindRepoRoot(unittest.TestCase):
    def test_finds_repo_from_self(self):
        root = find_repo_root()
        self.assertIsNotNone(root)
        assert root is not None
        self.assertTrue(
            (root / "pyproject.toml").exists() or (root / ".git").exists()
        )

    def test_finds_repo_from_subdir(self):
        root = find_repo_root()
        assert root is not None
        candidate = None
        for sub in ("formal_verification", "tests", "proof_artifacts"):
            p = root / sub
            if p.is_dir():
                candidate = p
                break
        if candidate is None:
            self.skipTest("no known subdirectory available")
        found = find_repo_root(candidate)
        self.assertEqual(found.resolve(), root.resolve())

    def test_returns_none_for_unrelated_dir(self):
        # C:/Windows (or /usr on POSIX) should not have a QECTOR repo.
        unrelated = Path("C:/Windows") if os.name == "nt" else Path("/usr")
        self.assertIsNone(find_repo_root(unrelated))


# ----------------------------------------------------------------------
# 3.  Artifact table
# ----------------------------------------------------------------------

class TestArtifactTable(unittest.TestCase):
    def test_canonical_keys_present(self):
        for k in ("lean", "coq", "isabelle"):
            self.assertIn(k, ARTIFACT_TABLE)
            self.assertIn("source", ARTIFACT_TABLE[k])
            self.assertIn("bridge", ARTIFACT_TABLE[k])
            self.assertIn("compiled_candidates", ARTIFACT_TABLE[k])

    def test_sources_use_pure_posix_paths(self):
        for k, cfg in ARTIFACT_TABLE.items():
            self.assertIsInstance(
                cfg["source"], PurePosixPath,
                f"source for {k!r} is not PurePosixPath",
            )
            # No Windows-only backslashes in the constant.
            self.assertNotIn("\\", str(cfg["source"]))
            self.assertIn("/", str(cfg["source"]))

    def test_canonical_keys_matches_table(self):
        self.assertEqual(set(CANONICAL_KEYS), set(ARTIFACT_TABLE.keys()))


# ----------------------------------------------------------------------
# 4.  build_artifact_record
# ----------------------------------------------------------------------

class TestBuildArtifactRecord(unittest.TestCase):
    def test_lean_record_auto_detects(self):
        rec = build_artifact_record("lean")
        self.assertEqual(rec["key"], "lean")
        self.assertIsNotNone(rec["source_sha256"])
        self.assertEqual(len(rec["source_sha256"]), 64)
        self.assertIn(rec["compilation_status"], ("compiled", "source_only"))
        if rec["compilation_status"] == "compiled":
            self.assertIsNotNone(rec["compiled_sha256"])
            self.assertFalse(rec["pending_compile"])
        else:
            self.assertIsNone(rec["compiled_sha256"])
            self.assertTrue(rec["pending_compile"])

    def test_all_keys(self):
        # `compilation_status` is derived honestly from what actually
        # exists on disk (see proof_hashes.build_artifact_record):
        # "compiled" once a real .vo/.olean/.thy.ML is found, else
        # "source_only". It is therefore per-key, not a blanket
        # constant across CANONICAL_KEYS -- e.g. once QectorCoq.vo
        # exists (coqc/coqchk verified this session), coq's status is
        # genuinely "compiled", while lean/isabelle remain
        # "source_only" until their own toolchains are actually run.
        for k in CANONICAL_KEYS:
            rec = build_artifact_record(k)
            self.assertEqual(rec["key"], k)
            self.assertIsNotNone(rec["source_sha256"])
            self.assertIn(rec["compilation_status"], ("compiled", "source_only"))
            if rec["compilation_status"] == "compiled":
                self.assertIsNotNone(rec["compiled_sha256"])
                self.assertFalse(rec["pending_compile"])
            else:
                self.assertIsNone(rec["compiled_sha256"])
                self.assertTrue(rec["pending_compile"])

    def test_unknown_key_raises(self):
        with self.assertRaises(KeyError):
            build_artifact_record("nonexistent-tool")

    def test_explicit_repo_root(self):
        root = find_repo_root()
        assert root is not None
        rec = build_artifact_record("coq", repo_root=root)
        self.assertEqual(rec["key"], "coq")
        self.assertIsNotNone(rec["source_sha256"])

    def test_no_repo_root_returns_honest_record(self):
        # Stub the auto-detector to return None.
        import formal_verification.proof_hashes as ph
        original = ph.find_repo_root
        ph.find_repo_root = lambda *a, **kw: None
        try:
            rec = build_artifact_record("lean", repo_root=None)
            self.assertEqual(rec["compilation_status"], "no_repo_root")
            self.assertIsNone(rec["source_sha256"])
            self.assertTrue(rec["pending_compile"])
        finally:
            ph.find_repo_root = original

    def test_missing_source_returns_honest_record(self):
        # A temp dir with pyproject.toml but no source file.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            (tmp_p / "pyproject.toml").write_text("[project]\nname='fake'\n")
            (tmp_p / "formal_verification" / "lean").mkdir(parents=True)
            rec = build_artifact_record("lean", repo_root=tmp_p)
            self.assertEqual(rec["compilation_status"], "missing_source")
            self.assertIsNone(rec["source_sha256"])


# ----------------------------------------------------------------------
# 5.  summary
# ----------------------------------------------------------------------

class TestSummary(unittest.TestCase):
    def test_summary_returns_all_keys(self):
        s = summary()
        self.assertEqual(set(s.keys()), set(CANONICAL_KEYS))
        for k, rec in s.items():
            self.assertEqual(rec["key"], k)


# ----------------------------------------------------------------------
# 6.  Schema
# ----------------------------------------------------------------------

class TestBridgeSchemaVersion(unittest.TestCase):
    def test_schema_version_is_a_string(self):
        self.assertIsInstance(BRIDGE_SCHEMA_VERSION, str)
        self.assertTrue(BRIDGE_SCHEMA_VERSION.startswith("qector-proof-artifact-"))


# ----------------------------------------------------------------------
# 7.  CLI  (in-process, fast)
# ----------------------------------------------------------------------

class TestCLI(unittest.TestCase):
    """In-process tests of the CLI entry point.

    The CLI is invoked as `python -m formal_verification.proof_hashes`
    in real use, but launching a fresh Python process per test is
    prohibitively slow (Z3 import dominates).  We therefore exercise
    `main(argv)` directly: it is the same code path that the console
    script and `python -m` both call.

    A single end-to-end smoke test that actually runs `python -m` is
    in `TestCLISubprocessSmoke` and is opt-in via
    `QECTOR_PROOF_HASHES_CLI_TESTS=1` because it pays the full import
    cost once.
    """

    def _run_main(self, argv):
        from formal_verification.proof_hashes import main
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = main(argv)
            except SystemExit as e:
                return e.code, out.getvalue(), err.getvalue()
        return rc, out.getvalue(), err.getvalue()

    def test_main_print_lean(self):
        rc, out, err = self._run_main(["--print", "--key", "lean"])
        self.assertEqual(rc, 0, msg=err)
        body = json.loads(out)
        self.assertIn("lean", body)
        self.assertIsNotNone(body["lean"]["source_sha256"])

    def test_main_print_all(self):
        rc, out, _ = self._run_main(["--print"])
        self.assertEqual(rc, 0)
        body = json.loads(out)
        self.assertEqual(set(body.keys()), set(CANONICAL_KEYS))

    def test_main_default_is_print(self):
        rc, out, _ = self._run_main([])
        self.assertEqual(rc, 0)
        body = json.loads(out)
        self.assertEqual(set(body.keys()), set(CANONICAL_KEYS))

    def test_main_unknown_key_exits_2(self):
        rc, _, _ = self._run_main(["--key", "nonexistent"])
        self.assertEqual(rc, 2)

    def test_main_help_exits_0(self):
        rc, _, _ = self._run_main(["--help"])
        self.assertEqual(rc, 0)

    def test_main_write_updates_bridges(self):
        root = find_repo_root()
        assert root is not None
        rc, _, err = self._run_main(["--write", "--root", str(root)])
        self.assertEqual(rc, 0, msg=err)
        self._assert_bridges_consistent(root)

    def _assert_bridges_consistent(self, root: Path) -> None:
        """Shared helper: every bridge must have proof_artifact,
        correct schema, and a sidecar SHA-256 that matches the file."""
        for k in CANONICAL_KEYS:
            bridge_path = root / Path(str(ARTIFACT_TABLE[k]["bridge"]))
            sidecar = bridge_path.with_suffix(bridge_path.suffix + ".sha256")
            self.assertTrue(sidecar.exists(),
                            f"sidecar missing for {bridge_path}")
            with bridge_path.open(encoding="utf-8") as f:
                body = json.load(f)
            self.assertIn("proof_artifact", body)
            self.assertEqual(body["proof_artifact"]["key"], k)
            self.assertEqual(body["proof_artifact_schema"], BRIDGE_SCHEMA_VERSION)
            # Sidecar SHA-256 must match the actual file content.
            with bridge_path.open("rb") as f:
                expected = hashlib.sha256(f.read()).hexdigest()
            with sidecar.open(encoding="utf-8") as f:
                recorded = f.read().split()[0]
            self.assertEqual(recorded, expected,
                             f"sidecar mismatch for {bridge_path}")


class TestBridgeConsistency(unittest.TestCase):
    """Direct check that the three proof_artifact bridges, as they sit
    on disk, are consistent with their sidecar SHA-256s.  This is the
    test the orphan `__check_bridges_oneshot.py` used to perform; it
    has been promoted here so the check is part of the regular test
    suite."""

    def test_bridges_consistent_with_sidecars(self):
        root = find_repo_root()
        assert root is not None
        for k in CANONICAL_KEYS:
            bridge_path = root / Path(str(ARTIFACT_TABLE[k]["bridge"]))
            if not bridge_path.exists():
                self.skipTest(f"bridge {bridge_path} not present")
            with bridge_path.open("rb") as f:
                file_h = hashlib.sha256(f.read()).hexdigest()
            sidecar = bridge_path.with_suffix(bridge_path.suffix + ".sha256")
            self.assertTrue(sidecar.exists(),
                            f"sidecar missing for {bridge_path}")
            with sidecar.open(encoding="utf-8") as f:
                recorded = f.read().split()[0]
            self.assertEqual(
                recorded, file_h,
                f"sidecar SHA-256 mismatch for {bridge_path}",
            )
            with bridge_path.open(encoding="utf-8") as f:
                body = json.load(f)
            self.assertEqual(body["proof_artifact"]["key"], k)
            self.assertEqual(
                body["proof_artifact_schema"], BRIDGE_SCHEMA_VERSION,
            )


# ----------------------------------------------------------------------
# 8.  CLI subprocess smoke  (opt-in)
# ----------------------------------------------------------------------

class TestCLISubprocessSmoke(unittest.TestCase):
    """End-to-end CLI smoke test via `python -m`.

    Skipped by default because launching a fresh Python process pays
    the full package import cost (Z3 dominates).  Enable with
    `QECTOR_PROOF_HASHES_CLI_TESTS=1`.
    """

    @classmethod
    def setUpClass(cls):
        if os.environ.get("QECTOR_PROOF_HASHES_CLI_TESTS") != "1":
            raise unittest.SkipTest(
                "subprocess CLI test skipped; set "
                "QECTOR_PROOF_HASHES_CLI_TESTS=1 to enable"
            )
        cls.repo_root = find_repo_root()
        assert cls.repo_root is not None

    def test_submodule_invocation(self):
        r = subprocess.run(
            [sys.executable, "-m", "formal_verification.proof_hashes",
             "--print", "--key", "lean"],
            cwd=str(self.repo_root),
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, msg=r.stderr)
        body = json.loads(r.stdout)
        self.assertIn("lean", body)
        # The lazy __getattr__ in formal_verification/__init__.py
        # should suppress the runpy warning.
        self.assertNotIn("RuntimeWarning", r.stderr)

    def test_package_invocation_via_main_module(self):
        r = subprocess.run(
            [sys.executable, "-m", "formal_verification", "hashes",
             "--print", "--key", "isabelle"],
            cwd=str(self.repo_root),
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, msg=r.stderr)
        body = json.loads(r.stdout)
        self.assertIn("isabelle", body)
        self.assertNotIn("RuntimeWarning", r.stderr)

    def test_package_invocation_no_subcommand_prints_help(self):
        r = subprocess.run(
            [sys.executable, "-m", "formal_verification"],
            cwd=str(self.repo_root),
            capture_output=True, text=True,
        )
        # No subcommand: prints help, returns 0.
        self.assertEqual(r.returncode, 0, msg=r.stderr)
        self.assertIn("usage:", r.stdout)
        self.assertIn("hashes", r.stdout)


class TestPackageMainEntry(unittest.TestCase):
    """In-process test of `python -m formal_verification` dispatch."""

    def test_hashes_subcommand(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        from formal_verification.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            rc = main(["hashes", "--print", "--key", "coq"])
        self.assertEqual(rc, 0)
        body = json.loads(buf.getvalue())
        self.assertIn("coq", body)

    def test_no_subcommand_returns_zero(self):
        from formal_verification.__main__ import main
        import io
        from contextlib import redirect_stdout, redirect_stderr
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = main([])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
