# Threat Model — contract-guard v1.0.0

`contract-guard` is designed to audit untrusted repositories and AI-generated git diffs safely on developer workstations and CI runners.

## Assets Protected
- CI merge integrity (preventing silently weakened assertions, skipped tests, and deleted edge cases).
- Developer host filesystem & process isolation during static analysis.
- Credential hygiene (detecting hardcoded live keys before push).

## Threats & Mitigations

| Threat | Mitigation |
|---|---|
| **Arbitrary code execution from untrusted target repos** | `check_path`, `scan_repo`, and `scaffold_contract` NEVER `import`, `exec`, or `eval` scanned files. Python files are parsed strictly with `ast.parse()`. |
| **Symlink escape / path traversal** | Directory traversal skips all symlinks (`p.is_symlink()`) and enforces `p.resolve().relative_to(root.resolve())`. |
| **Resource exhaustion / zip-bomb source files** | Hard bounds: `5 MB` max per file (`MAX_FILE_BYTES`), `10,000` max files per scan (`MAX_FILES`), `30s` total scan timeout (`MAX_SCAN_SECONDS`), and `20s` git subprocess timeout. |
| **Unintended file modification via MCP** | `contract_scaffold` over stdio MCP is strictly read-only (`applied: false`). Disk writes happen ONLY via explicit CLI `--apply`. |
| **Telemetry / data exfiltration** | 100% Python stdlib, zero network calls, zero analytics, offline-first. |
| **Shell injection in `git diff`** | `subprocess.run(["git", "-C", str(repo_dir), "diff", "--unified=0", base], shell=False)` with list arguments — never `shell=True`. |

## Out of Scope / Honest Limitations
- Static regex/AST checks cannot prove semantic equivalence of arbitrary business logic; pair static diff gates with runtime `@contract(requires=..., ensures=...)` decorators and real unit/integration tests.
- Secret detection catches common live token prefixes; combine with dedicated org-wide secret scanning for custom token formats.
