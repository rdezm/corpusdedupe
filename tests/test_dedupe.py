import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from corpusdedupe.cli import main
from corpusdedupe.dedupe import jaccard, shingle_hashes, split_paragraphs, tokenize
from corpusdedupe.store import Index


class TokenizeTest(unittest.TestCase):
    def test_lowercases_and_splits(self):
        self.assertEqual(tokenize("SSH Config, Keys!"), ["ssh", "config", "keys"])

    def test_collapses_whitespace(self):
        self.assertEqual(tokenize("a\n\n  b\tc"), ["a", "b", "c"])


class SplitParagraphsTest(unittest.TestCase):
    def test_blank_lines_separate_blocks(self):
        text = "first block\n\nsecond block\n\n\nthird"
        self.assertEqual(split_paragraphs(text), ["first block", "second block", "third"])

    def test_windows_newlines(self):
        self.assertEqual(split_paragraphs("a\r\n\r\nb"), ["a", "b"])


class ShingleTest(unittest.TestCase):
    def test_window_count(self):
        self.assertEqual(len(shingle_hashes(["a", "b", "c", "d"], 3)), 2)

    def test_short_input_has_no_shingles(self):
        self.assertEqual(shingle_hashes(["a"], 5), set())

    def test_requires_positive_size(self):
        with self.assertRaises(ValueError):
            shingle_hashes(["a"], 0)


class JaccardTest(unittest.TestCase):
    def test_identical_sets_score_one(self):
        hashes = shingle_hashes(tokenize("alpha beta gamma delta"), 2)
        self.assertEqual(jaccard(hashes, hashes), 1.0)

    def test_disjoint_sets_score_zero(self):
        self.assertEqual(jaccard({"a"}, {"b"}), 0.0)

    def test_empty_sets_score_one(self):
        self.assertEqual(jaccard(set(), set()), 1.0)


class IndexTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = Index.open(Path(tmp) / "idx.db")
            para_id = index.add("notes.md", 0, "preview", {"x", "y"})
            index.commit()
            self.assertEqual(index.lookup(para_id)[0], "notes.md")
            self.assertEqual(index.candidates({"y", "z"}), [para_id])
            self.assertEqual(index.count(), 1)
            index.close()


class CliTest(unittest.TestCase):
    def write_corpus(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        body = (
            "The ssh client reads its configuration from a system wide file.\n\n"
            "The ssh client reads its configuration from a system-wide file.\n\n"
            "Unrelated paragraph about key rotation schedules and audits.\n"
        )
        (root / "ssh.md").write_text(body, encoding="utf-8")

    def test_duplicate_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "corpus"
            self.write_corpus(corpus)
            report = Path(tmp) / "report.json"
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(
                    [
                        str(corpus),
                        "--shingle",
                        "2",
                        "--threshold",
                        "0.5",
                        "--json",
                        str(report),
                    ]
                )
            self.assertEqual(code, 0)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["kept"], 2)
            self.assertEqual(len(data["duplicates"]), 1)
            self.assertEqual(data["duplicates"][0]["similarity"], 1.0)
            self.assertIn("near-duplicates", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
