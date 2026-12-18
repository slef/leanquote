"""Keep the shipped, independently verified example export complete and current."""

from pathlib import Path
import unittest

from test_exporter import parse_export


ROOT = Path(__file__).resolve().parents[1]


class ExampleTests(unittest.TestCase):
    def test_source_snapshot_and_verified_axioms(self):
        headers, entries, snapshot = parse_export(
            (ROOT / "example/Abstract.leanquote").read_text(encoding="utf-8")
        )
        self.assertEqual(headers["@@leanquote-export"], "4")
        self.assertEqual(headers["@@commit"], "7d45c7871eef046948d9b8d20671ad0b7de55878")
        self.assertEqual(headers["@@gitpath"], "lean/TranslationTiling/Abstract.lean")
        self.assertEqual(headers["@@gitstate"], "clean")
        self.assertTrue(headers["@@lean"].startswith("4.35.0"))
        self.assertEqual(headers["@@module"], "TranslationTiling.Abstract")
        self.assertEqual(headers["@@source"], "TranslationTiling/Abstract.lean")
        self.assertEqual(headers["@@olean"],
                         ".lake/build/lib/lean/TranslationTiling/Abstract.olean")
        self.assertTrue(headers["@@trace"])
        source = (ROOT / "example/TranslationTiling/Abstract.lean").read_text(
            encoding="utf-8"
        )
        self.assertEqual(snapshot, source.splitlines())
        # Independently checked with #print axioms in the original Lean project.
        empty = {"Point", "Prototile", "Tiles"}
        standard = {
            "Adjacent", "Connected", "tiling_coRE_complete", "tiling_undecidable",
            "RealPoint", "Solid", "RealTiles", "real_tiling_coRE_complete",
            "real_tiling_undecidable",
        }
        prefix = "TranslationTiling.Abstract."
        self.assertEqual(set(entries), {prefix + name for name in empty | standard})
        for name in empty | standard:
            with self.subTest(name=name):
                expected = ({"propext", "Classical.choice", "Quot.sound"}
                            if name in standard else set())
                self.assertEqual(set(entries[prefix + name]["axioms"]), expected)
                self.assertTrue(entries[prefix + name]["code"])
                start, col, end, end_col = entries[prefix + name]["selection"]
                self.assertEqual(start, end)
                self.assertEqual(snapshot[start-1][col:end_col], name)
                if entries[prefix + name]["kind"] == "theorem":
                    code = "\n".join(entries[prefix + name]["code"])
                    self.assertEqual("\n".join(entries[prefix + name]["statement"]),
                                     code.rsplit(" :=", 1)[0] + " := ...")


if __name__ == "__main__":
    unittest.main()
