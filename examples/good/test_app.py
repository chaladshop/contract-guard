"""Clean example tests proving all 3 contracts hold."""
from __future__ import annotations

import unittest

from examples.good.app import apply_discount, calculate_total, withdraw
from contract_guard import ContractViolation


class TestGoodContracts(unittest.TestCase):
    def test_calculate_total_returns_expected_sum(self) -> None:
        self.assertEqual(calculate_total([10, 12, 20]), 42)

    def test_calculate_total_rejects_negative_item(self) -> None:
        with self.assertRaises(ContractViolation):
            calculate_total([10, -5])

    def test_apply_discount_edge_case(self) -> None:
        self.assertEqual(apply_discount(100, 20), 80)
        with self.assertRaises(ContractViolation):
            apply_discount(100, 150)

    def test_withdraw_blocks_overdraft(self) -> None:
        self.assertEqual(withdraw(100, 40), 60)
        with self.assertRaises(ContractViolation):
            withdraw(50, 80)


if __name__ == "__main__":
    unittest.main()
