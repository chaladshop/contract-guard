# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 1.0.x   | Yes       |

## Threat Model & Local-First Design

`contract-guard` is a zero-dependency, local-first static AST and Git-diff verification gate plus stdio MCP server:

- **Zero network calls**: No outbound HTTP requests, telemetry, or analytics.
- **No arbitrary code execution**: AST analysis uses Python's standard `ast` module without `eval()` or `exec()`.
- **Read-only MCP tools**: `scaffold_contract` returns generated contract code as text and never mutates repository files on disk.

See [`THREAT_MODEL.md`](./THREAT_MODEL.md) for the full threat analysis.

## Reporting a Vulnerability

Please report security vulnerabilities responsibly via GitHub Private Security Advisories:

- https://github.com/chaladshop/contract-guard/security/advisories/new

Alternatively, email `security@chaladshop.store` with reproduction steps, affected version, and impact. We acknowledge reports within 48 hours and aim to release a fix for confirmed issues within 7 days.
