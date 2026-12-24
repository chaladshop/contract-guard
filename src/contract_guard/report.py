"""Rule explanations, contract patch scaffolding, and SARIF/text formatters."""
from __future__ import annotations

import ast
import difflib
from pathlib import Path
from typing import Any

from .ast_gate import RULES


def explain_rule(rule_id: str) -> dict[str, Any]:
    """Return structured explanation and fix example for a CG rule code or slug."""
    key = rule_id.strip().upper()
    if key in RULES:
        info = RULES[key]
        return {
            "found": True,
            "rule": key,
            "slug": info["slug"],
            "title": info["title"],
            "severity": info["severity"],
            "why": info["why"],
            "fix_example": info["fix_example"],
        }
    slug_low = rule_id.strip().lower()
    for code, info in RULES.items():
        if info["slug"] == slug_low:
            return {
                "found": True,
                "rule": code,
                "slug": info["slug"],
                "title": info["title"],
                "severity": info["severity"],
                "why": info["why"],
                "fix_example": info["fix_example"],
            }
    return {
        "found": False,
        "rule": rule_id,
        "title": "Unknown rule",
        "why": f"No rule matching '{rule_id}'. Available: {', '.join(sorted(RULES))}",
        "fix_example": "Run `contract-guard explain CG001`.",
    }


def scaffold_contract(path: Path, function_name: str, *, apply: bool = False) -> dict[str, Any]:
    """Generate a non-destructive unified diff adding `@contract(...)` to a Python function.

    Writes to disk ONLY when `apply=True` (CLI explicit opt-in; MCP always passes apply=False).
    """
    resolved = path.resolve()
    if not resolved.is_file():
        return {"ok": False, "applied": False, "error": f"File not found: {path}", "patch": ""}
    original = resolved.read_text(encoding="utf-8")
    tree = ast.parse(original, filename=str(resolved))

    target_node: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
            target_node = node
            break

    if target_node is None:
        return {
            "ok": False,
            "applied": False,
            "error": f"Function '{function_name}' not found in {path}",
            "patch": "",
        }

    lines = original.splitlines(keepends=True)
    arg_names = [a.arg for a in target_node.args.args if a.arg not in {"self", "cls"}]
    if arg_names:
        req_lambda = f"lambda {', '.join(arg_names)}: " + " and ".join(f"{a} is not None" for a in arg_names)
    else:
        req_lambda = "lambda: True"

    insert_idx = target_node.lineno - 1
    indent = " " * target_node.col_offset
    decorator_lines = [
        f"{indent}@contract(\n",
        f"{indent}    requires={req_lambda},\n",
        f"{indent}    ensures=lambda result: result is not None,\n",
        f"{indent})\n",
    ]

    new_lines = list(lines)
    new_lines[insert_idx:insert_idx] = decorator_lines

    if "from contract_guard import contract" not in original:
        import_line = "from contract_guard import contract\n"
        # Insert after module docstring / __future__ imports
        pos = 0
        if new_lines and new_lines[0].startswith("#!"):
            pos = 1
        while pos < len(new_lines) and (
            new_lines[pos].startswith("from __future__")
            or new_lines[pos].strip().startswith('"""')
            or new_lines[pos].strip() == ""
        ):
            pos += 1
        new_lines.insert(pos, import_line)

    updated = "".join(new_lines)
    diff = "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{path.name}",
            tofile=f"b/{path.name}",
        )
    )
    if apply:
        resolved.write_text(updated, encoding="utf-8")
    return {
        "ok": True,
        "target_file": str(path),
        "function": function_name,
        "applied": bool(apply),
        "patch": diff,
    }


def format_text(report: dict[str, Any]) -> str:
    """Human-friendly concise CLI report."""
    lines = [report.get("summary", "")]
    for v in report.get("violations", []):
        lines.append(
            f"  {v.get('rule')} [{v.get('severity')}] {v.get('slug', '')} "
            f"{v.get('file')}:{v.get('line')} — {v.get('message')}"
        )
    return "\n".join(lines)


def format_sarif(report: dict[str, Any], version: str = "1.0.0") -> dict[str, Any]:
    """Produce SARIF 2.1.0 JSON for GitHub Code Scanning uploads."""
    level_map = {"CRITICAL": "error", "HIGH": "error", "MEDIUM": "warning", "LOW": "note"}
    results = []
    for v in report.get("violations", []):
        results.append({
            "ruleId": v.get("rule", "CG000"),
            "level": level_map.get(v.get("severity", "HIGH"), "warning"),
            "message": {"text": v.get("message", "")},
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": str(v.get("file", ""))},
                    "region": {"startLine": max(1, int(v.get("line", 1)))},
                }
            }],
        })
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "contract-guard",
                    "version": version,
                    "informationUri": "https://github.com/chaladshop/contract-guard",
                    "rules": [
                        {
                            "id": code,
                            "name": info["slug"],
                            "shortDescription": {"text": info["title"]},
                            "fullDescription": {"text": info["why"]},
                        }
                        for code, info in sorted(RULES.items())
                    ],
                }
            },
            "results": results,
        }],
    }
