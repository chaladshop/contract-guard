# Changelog

All notable changes to `contract-guard` are documented in this file.

## [1.0.0] - 2026-12-24
### Added
- Runtime `@contract(requires=..., ensures=...)` fail-closed decorator (`ContractViolation`) with process-wide contract registry.
- Static AST & pattern anti-cheat engine (`CG001`–`CG010`) with bounded resource caps (`5 MB/file`, `10k files`, `30s` wall time) and symlink escape protection.
- Git diff & raw unified diff anti-cheat gate detecting net-removed assertions, deleted `test_*` functions, removed `@contract` decorators, introduced `assert True`, and added test skips.
- Zero-dependency JSON-RPC 2.0 stdio MCP server exposing `contract_check`, `contract_scan`, `contract_explain`, and read-only `contract_scaffold`.
- CLI (`check`, `scan`, `explain`, `scaffold`, `mcp`, `self-test`, `version`) with text, JSON, and SARIF 2.1.0 output formats.
- Multi-agent plugin manifests (`.claude-plugin`, `.cursor-plugin`, `.grok-plugin`), `SKILL.md`, `glama.json`, `mcp.json`, `Dockerfile`, and GitHub Actions CI matrix (Python 3.11 & 3.12).
