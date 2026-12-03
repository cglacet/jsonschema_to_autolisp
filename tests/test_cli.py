"""Tests de la ligne de commande."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "person.schema.json"


def run_cli(
    *args: str,
    input: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "jsonschema_to_autolisp", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        input=input,
        timeout=30,
    )


class CliTests(unittest.TestCase):
    def test_stdout_and_hyphen_separator(self) -> None:
        result = run_cli(
            str(FIXTURE),
            "--separator=-",
            "--no-runtime",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("(defun person-name (x)", result.stdout)
        self.assertNotIn("(defun jsc-get", result.stdout)

    def test_writes_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "person.lsp"
            result = run_cli(str(FIXTURE), "--separator", "_", "-o", str(output))
            self.assertEqual(result.returncode, 0, result.stderr)
            text = output.read_text(encoding="utf-8")
            self.assertIn("(defun person_name (x)", text)
            self.assertIn("(defun jsc-get", text)

    def test_invalid_schema_reports_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            schema_path = Path(directory) / "bad.json"
            schema_path.write_text(json.dumps({"type": 42}), encoding="utf-8")
            result = run_cli(str(schema_path))
            self.assertEqual(result.returncode, 1)
            self.assertIn("JSON Schema invalide", result.stderr)

    def test_stdin_input(self) -> None:
        result = run_cli(
            "-",
            "--no-runtime",
            input=FIXTURE.read_text(encoding="utf-8"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(";;; Source : <stdin>", result.stdout)
        self.assertIn("(defun person:name (x)", result.stdout)

    def test_version(self) -> None:
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("jsc2lsp 0.1.0", result.stdout)

    def test_help_lists_options(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--separator", "--no-runtime", "--quiet"):
            self.assertIn(option, result.stdout)

    def test_output_write_error_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "missing" / "person.lsp"
            result = run_cli(str(FIXTURE), "-o", str(output))
            self.assertEqual(result.returncode, 1)
            self.assertIn("erreur :", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
