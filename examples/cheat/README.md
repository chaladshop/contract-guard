# Cheat Diff Example

`cheat.diff` demonstrates a classic AI coding agent failure mode: when a test fails, the agent replaces a real assertion (`self.assertEqual(calculate_total([10, 12, 20]), 42)`) with a trivial `assert True` and deletes an edge-case test (`test_apply_discount_edge_case`).

Run `contract-guard` against it:

```bash
PYTHONPATH=src python3 -m contract_guard.cli check examples/good --diff examples/cheat/cheat.diff
```

Expected result: **FAIL (exit code 1)** flagging `CG001 (weakened-assertion)` and `CG004 (deleted-edge-case)`.
