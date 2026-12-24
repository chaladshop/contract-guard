"""Example production module guarded with runtime @contract invariants."""
from __future__ import annotations

from contract_guard import contract


@contract(
    requires=lambda items: isinstance(items, list) and all(x >= 0 for x in items),
    ensures=lambda total: isinstance(total, (int, float)) and total >= 0,
)
def calculate_total(items: list[int]) -> int:
    return sum(items)


@contract(
    requires=lambda subtotal, pct: subtotal >= 0 and 0 <= pct <= 100,
    ensures=lambda final: final >= 0,
)
def apply_discount(subtotal: int, pct: int) -> int:
    return subtotal - (subtotal * pct // 100)


@contract(
    requires=lambda balance, amount: balance >= 0 and amount > 0 and amount <= balance,
    ensures=lambda remaining: remaining >= 0,
)
def withdraw(balance: int, amount: int) -> int:
    return balance - amount
