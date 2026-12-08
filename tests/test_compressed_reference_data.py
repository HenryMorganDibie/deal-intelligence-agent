import gzip
import tempfile
import unittest
from pathlib import Path

from src.utils.storage import read_text_or_gzip


class CompressedReferenceDataTests(unittest.TestCase):
    def test_plain_file_takes_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            path.write_text('{"source":"plain"}', encoding="utf-8")
            with gzip.open(str(path) + ".gz", "wt", encoding="utf-8") as handle:
                handle.write('{"source":"compressed"}')
            self.assertEqual(read_text_or_gzip(path), '{"source":"plain"}')

    def test_gzip_fallback_preserves_json(self):
        expected = '{"source":"compressed","rows":[1,2,3]}'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            with gzip.open(str(path) + ".gz", "wt", encoding="utf-8") as handle:
                handle.write(expected)
            self.assertEqual(read_text_or_gzip(path), expected)


if __name__ == "__main__":
    unittest.main()
