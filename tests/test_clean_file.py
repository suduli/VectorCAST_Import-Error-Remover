import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import clean_file_content as cfc  # noqa: E402

SAMPLE = (b"keep 1\r\nTEST.IMPORT_FAILURES:\r\nbad\r\n"
          b"TEST.END_IMPORT_FAILURES:\r\nkeep 2\r\n")


class CleanFileTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "test.c"
        self.cleaner = cfc.ContentCleaner()

    def tearDown(self):
        self.dir.cleanup()

    def test_block_removed_and_crlf_kept(self):
        self.path.write_bytes(SAMPLE)
        self.assertTrue(self.cleaner.clean_file(str(self.path)))
        out = self.path.read_bytes()
        self.assertNotIn(b"IMPORT_FAILURES", out)
        self.assertIn(b"keep 1\r\n", out)
        self.assertIn(b"keep 2\r\n", out)

    def test_backup_is_byte_exact(self):
        self.path.write_bytes(SAMPLE)
        self.cleaner.clean_file(str(self.path))
        self.assertEqual(Path(str(self.path) + ".bak").read_bytes(), SAMPLE)

    def test_repeated_runs_keep_earlier_backup(self):
        self.path.write_bytes(SAMPLE)
        self.cleaner.clean_file(str(self.path))
        second = SAMPLE.replace(b"bad", b"worse")
        self.path.write_bytes(second)
        self.cleaner.clean_file(str(self.path))
        self.assertEqual(Path(str(self.path) + ".bak").read_bytes(), SAMPLE)
        self.assertEqual(Path(str(self.path) + ".bak.1").read_bytes(), second)

    def test_invalid_utf8_left_untouched(self):
        data = b"TEST.IMPORT_FAILURES:\n\xff\xfe\nTEST.END_IMPORT_FAILURES:\n"
        self.path.write_bytes(data)
        self.assertFalse(self.cleaner.clean_file(str(self.path)))
        self.assertEqual(self.path.read_bytes(), data)
        self.assertFalse(Path(str(self.path) + ".bak").exists())

    def test_interrupted_write_keeps_original(self):
        self.path.write_bytes(SAMPLE)
        with mock.patch.object(cfc.os, "replace", side_effect=OSError("disk full")):
            self.assertFalse(self.cleaner.clean_file(str(self.path), backup=False))
        self.assertEqual(self.path.read_bytes(), SAMPLE)
        leftovers = [p for p in Path(self.dir.name).iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
