"""Unit tests for static AST & pattern anti-cheat gate."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from contract_guard import check_path, explain_rule, scaffold_contract, scan_repo


class TestAstGate(unittest.TestCase):
    def test_clean_python_file_scores_100(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "clean.py"
            p.write_text(
                "def add(a: int, b: int) -> int:\n"
                "    return a + b\n\n"
                "def test_add() -> None:\n"
                "    assert add(2, 3) == 5\n",
                encoding="utf-8",
            )
            res = check_path(Path(td), strict=True)
            self.assertTrue(res["ok"])
            self.assertEqual(res["score"], 100)
            self.assertEqual(res["violations"], [])

    def test_detects_trivial_assert_and_assertionless_test(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test_bad.py"
            trivial_kw = "assert " + "True"
            p.write_text(
                f"def test_trivial() -> None:\n    {trivial_kw}\n\n"
                "def test_empty() -> None:\n    x = 1 + 1\n    return None\n",
                encoding="utf-8",
            )
            res = check_path(p)
            rules = {v["rule"] for v in res["violations"]}
            self.assertFalse(res["ok"])
            self.assertIn("CG001", rules)
            self.assertIn("CG003", rules)

    def test_detects_skip_and_silent_except(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test_skip_case.py"
            skip_dec = "@unittest." + "skip('later')"
            silent_block = "try:\n    int('x')\nexcept Exception:\n    " + "pass\n"
            p.write_text(
                f"{skip_dec}\ndef test_skipped() -> None:\n    assert 1 + 1 == 2\n\n{silent_block}",
                encoding="utf-8",
            )
            res = check_path(p, strict=True)
            rules = {v["rule"] for v in res["violations"]}
            self.assertFalse(res["ok"])
            self.assertIn("CG002", rules)
            self.assertIn("CG005", rules)

    def test_scan_and_scaffold_non_destructive(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "service.py"
            original = "def compute_fee(amount: int) -> int:\n    return amount * 2\n"
            p.write_text(original, encoding="utf-8")
            inv = scan_repo(Path(td))
            self.assertEqual(inv["contracts"], 0)
            self.assertIn("service.py:compute_fee", inv["unguarded"])

            scaf = scaffold_contract(p, "compute_fee", apply=False)
            self.assertTrue(scaf["ok"])
            self.assertFalse(scaf["applied"])
            self.assertIn("@contract(", scaf["patch"])
            self.assertEqual(p.read_text(encoding="utf-8"), original)

    def test_explain_rule_lookup(self) -> None:
        info = explain_rule("CG001")
        self.assertTrue(info["found"])
        self.assertEqual(info["slug"], "weakened-assertion")
        by_slug = explain_rule("deleted-edge-case")
        self.assertTrue(by_slug["found"])
        self.assertEqual(by_slug["rule"], "CG004")


if __name__ == "__main__":
    unittest.main()
