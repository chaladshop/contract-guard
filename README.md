# contract-guard

**Stop AI agents breaking code contracts in CI.**

Rattle-inspired runtime `@contract(requires=..., ensures=...)` invariants, static AST & git-diff anti-cheat gate, and 4-tool stdio MCP server. Built with **Python >=3.11 stdlib only** — zero external dependencies, offline-first, zero telemetry, `$0/mo`.

![contract-guard 30-second live demo](https://www.chaladshop.store/demos/media/demo-contract-guard.gif)

[Watch 30s HD Demo (MP4)](https://www.chaladshop.store/demos/media/demo-contract-guard.mp4) · [Pro Pack ($29 one-time)](https://buy.stripe.com/bJe28qczr0HubiGe8McjS0d) · [Storefront](https://www.chaladshop.store)

---

## Why `contract-guard`?

When AI coding agents hit a failing test, they often "solve" the failure by weakening the contract:
- Replacing `assert calculate_total(items) == 42` with `assert True` (`CG001`)
- Adding `@pytest.mark.skip` / `@unittest.skip` / `it.skip(...)` (`CG002`)
- Leaving `test_*` functions with zero assertions (`CG003`)
- Deleting assertions or edge-case tests in the PR diff (`CG004`)
- Swallowing failures with `except: pass` or `|| true` in CI (`CG005`–`CG007`)

`contract-guard` blocks these anti-cheat edits **fail-closed (exit code `1`)** before merge, while letting you declare explicit runtime invariants with `@contract(requires=..., ensures=...)`.

---

## 30-Second Proof (Reproducible)

```bash
git clone https://github.com/chaladshop/contract-guard.git
cd contract-guard
bash scripts/demo.sh
```

What happens:
1. **`0–5s`**: `contract-guard check examples/good --strict` → `PASS: 2 file(s), 0 blocking violations (score 100/100)` (`3` runtime contracts verified).
2. **`5–15s`**: Inspect `examples/cheat/cheat.diff` (AI replaces `self.assertEqual(..., 42)` with `assert True` and deletes `test_apply_discount_edge_case`).
3. **`15–25s`**: `contract-guard check examples/good --diff examples/cheat/cheat.diff` → **`FAIL`** with `CG001 (weakened-assertion)` + `CG004 (deleted-edge-case)`, **exit code `1`** blocking CI merge.
4. **`25–30s`**: `contract-guard explain CG001` prints exact root-cause remediation.

---

## Install & Quick Start

```bash
# Install Agent Skill (Claude Code / Cursor / Codex / Hermes)
npx skills add chaladshop/contract-guard --skill contract-guard

# Or run directly from source (zero dependencies, Python >=3.11)
PYTHONPATH=src python3 -m contract_guard.cli check . --strict
PYTHONPATH=src python3 -m contract_guard.cli check . --diff HEAD~1
PYTHONPATH=src python3 -m contract_guard.cli scan src --json
PYTHONPATH=src python3 -m contract_guard.cli explain CG001
PYTHONPATH=src python3 -m contract_guard.cli scaffold examples/good/app.py calculate_total
```

### Runtime `@contract` Decorator

```python
from contract_guard import contract, ContractViolation

@contract(
    requires=lambda balance, amount: balance >= 0 and 0 < amount <= balance,
    ensures=lambda remaining: remaining >= 0,
)
def withdraw(balance: int, amount: int) -> int:
    return balance - amount
```

Violating either `requires` or `ensures` immediately raises `ContractViolation` (fail-closed).

---

## Stdio MCP Server (4 Tools)

Configure in Claude Code, Cursor, or Grok (manifests included in `.claude-plugin/`, `.cursor-plugin/`, `.grok-plugin/`, and `mcp.json`):

```json
{
  "mcpServers": {
    "contract-guard": {
      "command": "python3",
      "args": ["-m", "contract_guard.cli", "mcp"],
      "env": { "PYTHONPATH": "src" }
    }
  }
}
```

| Tool | Inputs | Behavior |
|---|---|---|
| `contract_check` | `{path, diff?, strict?}` | Static AST/pattern audit + optional git/unified diff anti-cheat gate |
| `contract_scan` | `{root, include?}` | Counts `@contract`-guarded vs unguarded public Python functions |
| `contract_explain` | `{rule}` | Explains `CG001`–`CG010` with concrete remediation example |
| `contract_scaffold` | `{path, function}` | Returns a unified diff proposing `@contract(...)` (**read-only over MCP**; writes only via CLI `--apply`) |

---

## Open-Core (MIT) vs Pro Pack ($29 One-Time)

The CLI, runtime `@contract` decorator, `CG001`–`CG010` rules, SARIF export, and 4-tool stdio MCP server are **MIT-licensed forever**.

Need production team rollout assets in 10 minutes? **[contract-guard Pro Pack ($29 one-time · use `LAUNCH20` for 20% off)](https://buy.stripe.com/bJe28qczr0HubiGe8McjS0d)** ships 8 ready-to-deploy files:
1. `pro-rules.yaml` — 40 expanded anti-cheat & invariant rules (weakened asserts, deleted tests, mocked SUT, hardcoded expected values, async swallow, CI bypasses).
2. `cheat-corpus.jsonl` — 120 labelled cheat & clean diff test fixtures with expected rule IDs for tuning your gate.
3. `ci-github.yml` — Drop-in GitHub Actions PR gate with SARIF 2.1.0 Code Scanning upload.
4. `ci-gitlab.yml` — Drop-in GitLab CI MR gate with JUnit XML test report integration.
5. `pre-commit-config.yaml` — Local staged-diff anti-cheat hook before `git commit`.
6. `report-template.html` — Offline, zero-dependency printable executive audit report template.
7. `migration-playbook.md` — 5-step rollout playbook for legacy repositories without breaking velocity.
8. `LICENSE-PRO.txt` — Commercial team license + free v1.x updates.

---

## Security & Honest Limits
- See [`THREAT_MODEL.md`](THREAT_MODEL.md): zero code execution (`ast.parse` only), symlink escape blocking, `5 MB/file`, `10k files`, `30s` scan caps, zero network calls.
- Static rules catch structural contract weakening and cheat patterns; pair with runtime `@contract` decorators and behavioral integration tests for full semantic coverage.

MIT License · Copyright (c) 2026 [Chaladshop AI Tools](https://www.chaladshop.store)
