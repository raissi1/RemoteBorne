#!/usr/bin/env python3
"""Fast, side-effect-free pre-flight checks for an RBM delivery."""

from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys
import tokenize
import zipfile
import xml.etree.ElementTree as ET


ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
REQUIRED_ENTRYPOINTS = (
    SRC / "RemoteBorneManager.py",
    SRC / "app.py",
    SRC / "ssh_manager.py",
    SRC / "test_sequence.py",
)


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def check_no_duplicate_manager() -> None:
    duplicate = SRC / "RemoteBorneManager - Copy.py"
    if duplicate.exists():
        fail(f"Duplicate manager file found: {duplicate}")
    print("[OK] No duplicate RemoteBorneManager copy file")


def check_python_syntax() -> None:
    py_files = sorted(SRC.glob("*.py"))
    if not py_files:
        fail("No Python files found in src/")
    for path in py_files:
        try:
            with tokenize.open(path) as handle:
                ast.parse(handle.read(), filename=str(path))
        except (OSError, SyntaxError, UnicodeError) as exc:
            fail(f"Syntax or encoding error in {path}: {exc}")
    print(f"[OK] AST syntax check passed for {len(py_files)} files")


def check_entrypoints() -> None:
    missing = [str(path) for path in REQUIRED_ENTRYPOINTS if not path.exists()]
    if missing:
        fail(f"Missing critical files: {', '.join(missing)}")
    print("[OK] Critical entrypoints exist")


def check_readable_test_sequence() -> None:
    source = (SRC / "test_sequence.py").read_text(encoding="utf-8")
    blocked_markers = ("exec(_marshal", "_PAYLOAD =", "marshal.loads")
    found = [marker for marker in blocked_markers if marker in source]
    if found:
        fail("Test Sequence must remain auditable; blocked marker(s): " + ", ".join(found))
    if "class TestSequenceWindow" not in source:
        fail("TestSequenceWindow class is missing")
    print("[OK] Test Sequence source is readable and auditable")


def check_delivery_documents() -> None:
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for language in ("FR", "EN"):
        folder = SRC / "documents" / language
        documents = sorted(folder.glob("RBM_V18_*.docx"))
        if len(documents) != 2:
            fail(f"Expected two V18 delivery documents in {folder}; found {len(documents)}")
        for path in documents:
            mirror = ROOT / "documents" / language / path.name
            if not mirror.is_file() or path.read_bytes() != mirror.read_bytes():
                fail(f"V18 document copy differs or is missing: {mirror}")
            try:
                with zipfile.ZipFile(path) as archive:
                    if archive.testzip() is not None:
                        fail(f"Corrupt DOCX: {path}")
                    tree = ET.fromstring(archive.read("word/document.xml"))
                    text = " ".join(node.text or "" for node in tree.findall(".//w:t", namespace))
                    for part in archive.namelist():
                        if part.startswith(("word/header", "word/footer")) and part.endswith(".xml"):
                            xml = ET.fromstring(archive.read(part))
                            label = " ".join(node.text or "" for node in xml.findall(".//w:t", namespace))
                            if "V18" not in label:
                                fail(f"Outdated document header/footer: {path} ({part})")
            except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError) as error:
                fail(f"Invalid DOCX {path}: {error}")
            for marker in ("V18", "machines.ini", "Bonjour", "export/review"):
                if marker not in text:
                    fail(f"Missing V18 documentation topic {marker}: {path}")
            if "Campaign_Validation" in path.name and not all(case in text for case in ("T120", "T139")):
                fail(f"Missing V18 validation cases: {path}")
    print("[OK] V18 EN/FR delivery documents are valid and synchronized")


def check_regression_tests() -> None:
    """Run the headless regression checks without leaving bytecode in the project."""
    tests = ROOT / "tests"
    if not tests.is_dir():
        fail("Regression test folder is missing")
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        details = (result.stdout + result.stderr).strip()
        fail(f"Regression tests failed:\n{details}")
    print("[OK] Headless regression tests passed")


def main() -> int:
    check_no_duplicate_manager()
    check_python_syntax()
    check_entrypoints()
    check_readable_test_sequence()
    check_delivery_documents()
    check_regression_tests()
    print("\n[SUCCESS] Quality gate passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
