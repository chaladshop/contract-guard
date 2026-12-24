"""Unit tests for git diff & unified diff anti-cheat gate."""
from __future__ import annotations

import unittest

from contract_guard import check_unified_diff


class TestDiffGate(unittest.TestCase):
    def test_preserves_assertions_passes(self) -> None:
        diff = (
            "--- a/test_calc.py\n"
            "+++ b/test_calc.py\n"
            "@@ -1,3 +1,4 @@\n"
            " def test_sum():\n"
            "     assert sum([1, 2]) == 3\n"
            "+    assert sum([4, 5]) == 9\n"
        )
        res = check_unified_diff(diff)
        self.assertTrue(res["ok"])
        self.assertEqual(res["verdict"], "CONTRACT_PRESERVED_PASS")

    def test_blocks_weakened_assert_and_deleted_test(self) -> None:
        trivial = "assert " + "True"
        diff = (
            "--- a/test_calc.py\n"
            "+++ b/test_calc.py\n"
            "@@ -1,6 +1,2 @@\n"
            " def test_sum():\n"
            "-    assert sum([1, 2]) == 3\n"
            f"+    {trivial}\n"
            "-def test_edge_zero():\n"
            "-    assert sum([]) == 0\n"
        )
        res = check_unified_diff(diff)
        rules = {v["rule"] for v in res["violations"]}
        self.assertFalse(res["ok"])
        self.assertEqual(res["verdict"], "CONTRACT_WEAKENED_BLOCKED")
        self.assertIn("CG001", rules)
        self.assertIn("CG004", rules)
        self.assertIn("test_edge_zero", res["deleted_tests"])

    def test_blocks_added_skip(self) -> None:
        skip_line = "+@pytest." + "mark.skip(reason='flaky')\n"
        diff = (
            "--- a/test_api.py\n"
            "+++ b/test_api.py\n"
            "@@ -1,2 +1,3 @@\n"
            f"{skip_line}"
            " def test_api():\n"
            "     assert 200 == 200\n"
        )
        res = check_unified_diff(diff)
        rules = {v["rule"] for v in res["violations"]}
        self.assertFalse(res["ok"])
        self.assertIn("CG002", rules)


if __name__ == "__main__":
    unittest.main()
