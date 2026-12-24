"""Zero-dependency JSON-RPC 2.0 stdio MCP server for contract-guard."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .ast_gate import check_path, scan_repo
from .diff_gate import check_git_diff, check_unified_diff
from .report import explain_rule, scaffold_contract

SERVER_VERSION = "1.0.0"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "contract_check",
        "description": "Audit a file or repository for weakened assertions, skipped tests, silent exception swallowing, secret leaks, and optional git/unified diff anti-cheat violations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File or repository directory path to audit statically.",
                },
                "diff": {
                    "type": "string",
                    "description": "Optional git ref (e.g. 'HEAD~1') or raw unified diff string to check for removed assertions or skipped tests.",
                },
                "strict": {
                    "type": "boolean",
                    "description": "Fail on MEDIUM findings as well as HIGH/CRITICAL.",
                    "default": False,
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "contract_scan",
        "description": "Inventory Python modules in a repository to report how many public functions have @contract guards versus unguarded functions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "root": {
                    "type": "string",
                    "description": "Root directory of the Python project to scan.",
                },
                "include": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional glob patterns to filter scanned files (e.g. ['src/*.py']).",
                },
            },
            "required": ["root"],
        },
    },
    {
        "name": "contract_explain",
        "description": "Explain a contract-guard rule ID (e.g. CG001) or slug (e.g. weakened-assertion) with remediation guidance and a concrete fix example.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rule": {
                    "type": "string",
                    "description": "Rule ID such as CG001..CG010 or slug such as weakened-assertion.",
                },
            },
            "required": ["rule"],
        },
    },
    {
        "name": "contract_scaffold",
        "description": "Generate a non-destructive unified diff patch proposing a @contract(requires=..., ensures=...) decorator for a Python function. Never writes to disk via MCP.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the Python source file.",
                },
                "function": {
                    "type": "string",
                    "description": "Name of the Python function to scaffold a contract for.",
                },
            },
            "required": ["path", "function"],
        },
    },
]


def _handle_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "contract_check":
        target = Path(str(args.get("path", ".")))
        strict = bool(args.get("strict", False))
        static_res = check_path(target, strict=strict)
        diff_arg = args.get("diff")
        if diff_arg:
            diff_str = str(diff_arg)
            if "\n" in diff_str or diff_str.startswith("--- ") or diff_str.startswith("diff --git"):
                diff_res = check_unified_diff(diff_str)
            else:
                repo_dir = target if target.is_dir() else target.parent
                diff_res = check_git_diff(repo_dir, base=diff_str)
            combined_violations = list(static_res["violations"]) + list(diff_res["violations"])
            ok = bool(static_res["ok"] and diff_res["ok"])
            return {
                "ok": ok,
                "score": static_res["score"] if diff_res["ok"] else max(0, static_res["score"] - 25),
                "violations": combined_violations,
                "diff_verdict": diff_res.get("verdict"),
                "summary": f"{static_res['summary']} | {diff_res['summary']}",
            }
        return static_res

    if name == "contract_scan":
        root = Path(str(args.get("root", ".")))
        include = args.get("include")
        inc_list = [str(x) for x in include] if isinstance(include, list) else None
        return scan_repo(root, include=inc_list)

    if name == "contract_explain":
        return explain_rule(str(args.get("rule", "")))

    if name == "contract_scaffold":
        # MCP strictly never modifies files on disk; CLI --apply is required.
        return scaffold_contract(Path(str(args.get("path", ""))), str(args.get("function", "")), apply=False)

    return {"ok": False, "error": f"Unknown tool: {name}"}


def handle_rpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        result: dict[str, Any] = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "contract-guard", "version": SERVER_VERSION},
        }
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        result = {"tools": MCP_TOOLS}
    elif method == "tools/call":
        tname = str(params.get("name", ""))
        targs = params.get("arguments") or {}
        if not isinstance(targs, dict):
            targs = {}
        payload = _handle_tool_call(tname, targs)
        result = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]}
    elif method == "ping":
        result = {}
    else:
        if mid is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve_stdio() -> int:
    """Run line-delimited JSON-RPC 2.0 MCP server on stdin/stdout."""
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(msg, dict):
            continue
        resp = handle_rpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
