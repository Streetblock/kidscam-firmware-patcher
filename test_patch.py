# SPDX-License-Identifier: MIT
"""Exercise the CLI with synthetic data only."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

import patch


# Known answer for a uniform 4 MiB test image filled with 0x55.
TEST_IMAGE = b"\x55" * (4 * 1024 * 1024)
TEST_RESULT = "7387d243dfcb5b4493467ab257fc8ee381845d019af6799d68d157309e085a01"


class PatchTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "source.bin"
        self.output = Path(directory.name) / "output.bin"
        self.source.write_bytes(TEST_IMAGE)
        for name, value in (("SOURCE_SHA256", sha256(TEST_IMAGE).hexdigest()),
                            ("TARGET_SHA256", TEST_RESULT)):
            override = mock.patch.object(patch, name, value)
            override.start()
            self.addCleanup(override.stop)

    def cli(self, *args):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return patch.main([str(arg) for arg in args])

    def test_patch_and_verify(self):
        self.assertEqual(self.cli("--check", self.source), 0)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.cli(self.source, self.output), 0)
        self.assertEqual(self.source.read_bytes(), TEST_IMAGE)
        result = self.output.read_bytes()
        self.assertEqual(len(result), len(TEST_IMAGE))
        self.assertEqual(sha256(result).hexdigest(), TEST_RESULT)
        self.assertEqual(self.cli("--check", self.output), 0)
        self.assertEqual(self.output.read_bytes(), result)

    def test_wrong_size_even_with_matching_hash(self):
        for data in (TEST_IMAGE[:-1], TEST_IMAGE + b"\x00"):
            with self.subTest(size=len(data)):
                self.source.write_bytes(data)
                with mock.patch.object(patch, "SOURCE_SHA256", sha256(data).hexdigest()):
                    self.assertEqual(self.cli("--check", self.source), 1)
                    self.assertEqual(self.cli(self.source, self.output), 1)
                self.assertFalse(self.output.exists())

    def test_wrong_input_hash(self):
        self.source.write_bytes(TEST_IMAGE[:-1] + b"\x00")
        self.assertEqual(self.cli("--check", self.source), 1)
        self.assertEqual(self.cli(self.source, self.output), 1)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b"keep me")
        self.assertEqual(self.cli(self.source, self.output), 1)
        self.assertEqual(self.output.read_bytes(), b"keep me")

    def test_no_in_place_patch(self):
        self.assertEqual(self.cli(self.source, self.source), 1)
        self.assertEqual(self.source.read_bytes(), TEST_IMAGE)

    def test_already_patched(self):
        self.assertEqual(self.cli(self.source, self.output), 0)
        second = self.output.with_name("second.bin")
        self.assertEqual(self.cli(self.output, second), 1)
        self.assertFalse(second.exists())
        self.assertEqual(sha256(self.output.read_bytes()).hexdigest(), TEST_RESULT)

    def test_wrong_result_hash_leaves_no_file(self):
        with mock.patch.object(patch, "TARGET_SHA256", "0" * 64):
            self.assertEqual(self.cli(self.source, self.output), 1)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.source.read_bytes(), TEST_IMAGE)


if __name__ == "__main__":
    unittest.main()
