"""Unit tests for runtime @contract(requires/ensures) invariants."""
from __future__ import annotations

import unittest

from contract_guard import ContractViolation, contract, registered_contracts


class TestRuntimeContracts(unittest.TestCase):
    def test_valid_call_passes(self) -> None:
        @contract(
            requires=lambda x, y: x >= 0 and y >= 0,
            ensures=lambda res: res >= 0,
            label="add_nonneg",
        )
        def add_nonneg(x: int, y: int) -> int:
            return x + y

        self.assertEqual(add_nonneg(4, 6), 10)
        names = [c["name"] for c in registered_contracts()]
        self.assertIn("add_nonneg", names)

    def test_requires_violation_fails_closed(self) -> None:
        @contract(requires=lambda n: n > 0)
        def reciprocal(n: float) -> float:
            return 1.0 / n

        with self.assertRaises(ContractViolation):
            reciprocal(0.0)

    def test_ensures_violation_fails_closed(self) -> None:
        @contract(ensures=lambda res: res >= 0)
        def buggy_delta(a: int, b: int) -> int:
            return a - b

        with self.assertRaises(ContractViolation):
            buggy_delta(2, 10)

    def test_empty_contract_rejected(self) -> None:
        with self.assertRaises(ValueError):
            contract()


if __name__ == "__main__":
    unittest.main()
