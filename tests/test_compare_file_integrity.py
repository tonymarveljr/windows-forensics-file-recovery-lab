"""Offline tests using synthetic files only; never access original lab evidence."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_file_integrity import CHUNK_SIZE, compare, fingerprint

SCRIPT = ROOT / "scripts" / "compare_file_integrity.py"
EXAMPLES = ROOT / "examples"


class FileIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, contents):
        path = self.root / name
        path.write_bytes(contents)
        return path

    def test_known_sha256(self):
        sample = self.write("sample.txt", b"abc")
        self.assertEqual(fingerprint(sample), {
            "bytes": 3,
            "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        })

    def test_matching_distinct_files(self):
        a = self.write("original.txt", b"synthetic evidence")
        b = self.write("copy.txt", b"synthetic evidence")
        report = compare(a, b)
        self.assertTrue(report["match"])
        self.assertEqual(a.read_bytes(), b"synthetic evidence")
        self.assertEqual(b.read_bytes(), b"synthetic evidence")

    def test_same_length_different_content(self):
        a = self.write("original.txt", b"specimen A")
        b = self.write("changed.txt", b"specimen B")
        report = compare(a, b)
        self.assertEqual(report["original"]["bytes"], report["candidate"]["bytes"])
        self.assertNotEqual(report["original"]["sha256"], report["candidate"]["sha256"])
        self.assertFalse(report["match"])

    def test_empty_files(self):
        a = self.write("empty-a.txt", b"")
        b = self.write("empty-b.txt", b"")
        self.assertTrue(compare(a, b)["match"])
        self.assertEqual(fingerprint(a)["bytes"], 0)

    def test_streaming_across_chunk_boundary(self):
        data = b"x" * CHUNK_SIZE + b"tail"
        sample = self.write("large.bin", data)
        self.assertEqual(fingerprint(sample), {
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        })

    def test_missing_and_directory_rejected(self):
        for path in (self.root / "missing.txt", self.root):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    fingerprint(path)

    def test_changed_metadata_rejected(self):
        sample = self.write("changed.txt", b"synthetic")
        actual = sample.stat()
        changed = SimpleNamespace(**{
            name: getattr(actual, name)
            for name in ("st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        })
        changed.st_mtime_ns += 1
        # Mock only the before/after descriptor metadata, not the file itself.
        with patch("compare_file_integrity.os.fstat", side_effect=[actual, changed]):
            with self.assertRaisesRegex(ValueError, "changed during hashing"):
                fingerprint(sample)

    def test_path_metadata_api_difference_does_not_reject_file(self):
        sample = self.write("stable.txt", b"synthetic")
        actual = sample.stat()
        different_path_metadata = SimpleNamespace(**{
            name: getattr(actual, name)
            for name in ("st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        })
        different_path_metadata.st_ctime_ns += 1
        # Model differing metadata representations from path and descriptor APIs.
        with patch.object(Path, "stat", return_value=different_path_metadata):
            self.assertEqual(fingerprint(sample)["sha256"],
                             hashlib.sha256(b"synthetic").hexdigest())

    def test_reopened_path_change_rejected(self):
        sample = self.write("replaced.txt", b"synthetic")
        actual = sample.stat()
        changed = SimpleNamespace(**{
            name: getattr(actual, name)
            for name in ("st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        })
        changed.st_ino += 1
        with patch("compare_file_integrity.os.fstat", side_effect=[actual, actual, changed]):
            with self.assertRaisesRegex(ValueError, "path changed during hashing"):
                fingerprint(sample)

    def test_public_examples_cli(self):
        for candidate, expected_status, expected_match in (
            ("synthetic-matching.txt", 0, True),
            ("synthetic-different.txt", 1, False),
        ):
            with self.subTest(candidate=candidate):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), str(EXAMPLES / "synthetic-original.txt"),
                     str(EXAMPLES / candidate)], capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, expected_status, result.stderr)
                self.assertEqual(json.loads(result.stdout)["match"], expected_match)

    def test_cli_missing_file_exit_status(self):
        a = self.write("original.txt", b"synthetic")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(a), str(self.root / "missing.txt")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Comparison error", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
