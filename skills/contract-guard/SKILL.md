---
name: contract-guard
description: Use when auditing AI-generated code diffs, enforcing runtime @contract(requires/ensures) invariants, or blocking weakened tests and assertion cheats in CI.
---

# contract-guard

Local-first, zero-dependency MIT CLI and 4-tool stdio MCP server that prevents AI coding agents from passing CI by weakening tests, deleting assertions, skipping failing cases, or swallowing exceptions.

## When to Trigger
- Reviewing an AI-generated pull request or git diff before merge.
- Auditing a repository for `assert True`, skipped tests, assertionless `test_*` functions, silent `except: pass`, or hardcoded secrets.
- Scaffolding `@contract(requires=..., ensures=...)` runtime invariants on critical Python functions.

## Workflows (4 stdio MCP Tools)
1. `contract_check(path, diff?, strict?)` — Run static AST/pattern checks and optional git/unified diff anti-cheat verification.
2. `contract_scan(root, include?)` — Inventory Python modules to list `@contract`-guarded vs unguarded public functions.
3. `contract_explain(rule)` — Inspect why a rule (`CG001`–`CG010`) fired and view a concrete remediation example.
4. `contract_scaffold(path, function)` — Generate a unified diff proposing `@contract(requires=..., ensures=...)`. **Never writes to disk via MCP**; review the patch and apply explicitly with `contract-guard scaffold <file> <fn> --apply`.

## CLI Quick Reference

```bash
PYTHONPATH=src python3 -m contract_guard.cli check examples/good --strict
PYTHONPATH=src python3 -m contract_guard.cli check examples/good --diff examples/cheat/cheat.diff
PYTHONPATH=src python3 -m contract_guard.cli scan src --json
PYTHONPATH=src python3 -m contract_guard.cli explain CG001
PYTHONPATH=src python3 -m contract_guard.cli mcp
```

## Safety Rules
- Never auto-apply patches returned by `contract_scaffold` without explicit human review.
- Never bypass a failing `contract-guard check` by weakening assertions or adding skip decorators; fix the underlying code instead.
- All scans are strictly static (`ast.parse` only) with zero code execution and zero network telemetry.
