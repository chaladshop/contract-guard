"""Static AST & pattern anti-cheat auditor (no code execution, bounded resources)."""
from __future__ import annotations

import ast
import fnmatch
import re
import time
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB per file
MAX_FILES = 10_000
MAX_SCAN_SECONDS = 30.0

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".mypy_cache",
    ".pytest_cache",
}
SCAN_EXTS = {".py", ".js", ".ts", ".mjs", ".cjs", ".sh", ".yml", ".yaml"}

RULES: dict[str, dict[str, str]] = {
    "CG001": {
        "slug": "weakened-assertion",
        "title": "Trivial or tautological assertion",
        "severity": "HIGH",
        "why": "Replacing a real assertion with `assert True` or `assert 1 == 1` hides regressions while making CI appear green.",
        "fix_example": "Replace `assert True` with an explicit postcondition check such as `assert calculate_total(items) == 42`.",
    },
    "CG002": {
        "slug": "skipped-test",
        "title": "Test skipped instead of fixed",
        "severity": "HIGH",
        "why": "Adding pytest/unittest skip decorators or JS test skip calls bypasses failing behavior instead of resolving the root cause.",
        "fix_example": "Remove the skip decorator and fix the underlying implementation or update the contract explicitly in a reviewed PR.",
    },
    "CG003": {
        "slug": "assertionless-test",
        "title": "Test function contains zero assertions",
        "severity": "HIGH",
        "why": "A `test_*` function with no assertions or `assertRaises`/`pytest.raises` checks executes code without verifying any invariant.",
        "fix_example": "Add deterministic assertions verifying both expected output and failure boundaries.",
    },
    "CG004": {
        "slug": "deleted-edge-case",
        "title": "Diff removes assertions or test cases",
        "severity": "HIGH",
        "why": "AI agents sometimes pass a failing suite by deleting assertions or test functions from the diff.",
        "fix_example": "Keep existing assertions intact and fix the production logic so every edge case passes.",
    },
    "CG005": {
        "slug": "silent-except",
        "title": "Silent exception swallowing (`except: pass`)",
        "severity": "MEDIUM",
        "why": "Catching `Exception` and doing `pass` masks broken invariants, network failures, and contract violations.",
        "fix_example": "Catch the narrowest expected exception type and either re-raise, log structured context, or return an explicit error result.",
    },
    "CG006": {
        "slug": "bare-except",
        "title": "Bare `except:` clause",
        "severity": "MEDIUM",
        "why": "Bare `except:` intercepts `KeyboardInterrupt`, `SystemExit`, and `ContractViolation` silently.",
        "fix_example": "Use `except SpecificError as exc:` and let fatal signals and contract violations propagate.",
    },
    "CG007": {
        "slug": "ci-error-swallow",
        "title": "Shell/CI command swallows non-zero exit status",
        "severity": "MEDIUM",
        "why": "Appending a shell OR-true fallback or forced zero exit to test/lint commands makes CI report success even when checks fail.",
        "fix_example": "Remove the shell error-swallowing fallback so non-zero exit codes block merges fail-closed.",
    },
    "CG008": {
        "slug": "secret-leak",
        "title": "Potential hardcoded live secret detected",
        "severity": "CRITICAL",
        "why": "Hardcoded live API keys or tokens in source or test fixtures expose production accounts immediately upon push.",
        "fix_example": "Load secrets from environment variables or a local encrypted vault; use clearly synthetic placeholders in tests.",
    },
    "CG009": {
        "slug": "mocked-sut",
        "title": "System-under-test replaced with hardcoded return value",
        "severity": "HIGH",
        "why": "Patching the exact function under test to return the expected value proves nothing about real behavior.",
        "fix_example": "Mock only external I/O boundaries (HTTP/DB/clock) and assert against the real function implementation.",
    },
    "CG010": {
        "slug": "syntax-error",
        "title": "Python file failed AST parsing",
        "severity": "CRITICAL",
        "why": "Unparseable source files cannot be verified statically and will fail at runtime.",
        "fix_example": "Fix the syntax error and re-run `contract-guard check`.",
    },
}

_REGEX_CHECKS: list[tuple[str, re.Pattern[str], str, str]] = [
    (
        "CG002",
        re.compile(r"@(?:pytest\.mark\.skip|unittest\.skip)|\b(?:it|test|describe)\.skip\s*\(|\bx(?:it|describe)\s*\("),
        "HIGH",
        "Test skipped instead of fixed",
    ),
    (
        "CG007",
        re.compile(r"\|\|\s*true\b"),
        "MEDIUM",
        "Shell/CI error swallowing pattern masks failing commands",
    ),
    (
        "CG008",
        re.compile(
            r"(?:"
            + "sk_" + r"live_[A-Za-z0-9]{12,}|"
            + "rk_" + r"live_[A-Za-z0-9]{12,}|"
            + "ghp_" + r"[A-Za-z0-9]{20,}|"
            + "AKIA" + r"[0-9A-Z]{16}|"
            + "AIza" + r"[0-9A-Za-z_-]{35})"
        ),
        "CRITICAL",
        "Potential hardcoded live secret detected",
    ),
]


def _is_within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _is_tautology_expr(expr: ast.expr) -> bool:
    if isinstance(expr, ast.Constant) and expr.value is True:
        return True
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        if isinstance(expr.operand, ast.Constant) and expr.operand.value is False:
            return True
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
        op = expr.ops[0]
        left, right = expr.left, expr.comparators[0]
        if isinstance(op, (ast.Eq, ast.Is)) and isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
            if left.value == right.value:
                return True
    return False


def _has_real_assertion(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for sub in ast.walk(fn_node):
        if isinstance(sub, ast.Assert):
            return True
        if isinstance(sub, ast.Call):
            if isinstance(sub.func, ast.Attribute):
                if sub.func.attr.startswith("assert") or sub.func.attr in {"raises", "warns", "fail"}:
                    return True
            elif isinstance(sub.func, ast.Name) and sub.func.id in {"raises", "fail"}:
                return True
    return False


def _is_silent_handler(handler: ast.ExceptHandler) -> bool:
    if len(handler.body) == 1:
        stmt = handler.body[0]
        if isinstance(stmt, ast.Pass):
            return True
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            return True
    return False


def _check_python_ast(path: Path, text: str) -> list[dict[str, Any]]:
    violations: list[dict[str, Any]] = []
    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        return [{
            "rule": "CG010",
            "slug": RULES["CG010"]["slug"],
            "file": str(path),
            "line": exc.lineno or 1,
            "severity": "CRITICAL",
            "message": f"Python syntax error: {exc.msg}",
        }]

    lines = text.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert) and _is_tautology_expr(node.test):
            violations.append({
                "rule": "CG001",
                "slug": RULES["CG001"]["slug"],
                "file": str(path),
                "line": node.lineno,
                "severity": "HIGH",
                "message": "Trivial/tautological assertion weakens contract",
                "snippet": lines[node.lineno - 1].strip()[:120] if 0 < node.lineno <= len(lines) else "",
            })
        elif isinstance(node, ast.ExceptHandler):
            if node.type is None:
                violations.append({
                    "rule": "CG006",
                    "slug": RULES["CG006"]["slug"],
                    "file": str(path),
                    "line": node.lineno,
                    "severity": "MEDIUM",
                    "message": "Bare `except:` intercepts SystemExit/KeyboardInterrupt/ContractViolation",
                    "snippet": lines[node.lineno - 1].strip()[:120] if 0 < node.lineno <= len(lines) else "",
                })
            if _is_silent_handler(node):
                violations.append({
                    "rule": "CG005",
                    "slug": RULES["CG005"]["slug"],
                    "file": str(path),
                    "line": node.lineno,
                    "severity": "MEDIUM",
                    "message": "Silent exception handler (`except ...: pass`) hides failures",
                    "snippet": lines[node.lineno - 1].strip()[:120] if 0 < node.lineno <= len(lines) else "",
                })
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            if not _has_real_assertion(node):
                violations.append({
                    "rule": "CG003",
                    "slug": RULES["CG003"]["slug"],
                    "file": str(path),
                    "line": node.lineno,
                    "severity": "HIGH",
                    "message": f"Test `{node.name}` contains zero assertions (weakened contract)",
                    "snippet": f"def {node.name}(...)",
                })
    return violations


def check_file(path: Path) -> list[dict[str, Any]]:
    """Audit a single file statically with bounded size caps."""
    if not path.is_file():
        return []
    if path.stat().st_size > MAX_FILE_BYTES:
        return [{
            "rule": "CG010",
            "slug": "resource-cap",
            "file": str(path),
            "line": 1,
            "severity": "MEDIUM",
            "message": f"Skipped file exceeding {MAX_FILE_BYTES} byte safety cap",
        }]
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        return [{
            "rule": "CG010",
            "slug": "read-error",
            "file": str(path),
            "line": 1,
            "severity": "MEDIUM",
            "message": f"Could not read file: {exc}",
        }]

    violations: list[dict[str, Any]] = []
    lines = text.splitlines()
    for rule_id, rx, sev, msg in _REGEX_CHECKS:
        for m in rx.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            line_txt = lines[line_no - 1].strip() if 0 < line_no <= len(lines) else ""
            if "re.compile(" in line_txt or "_REGEX_CHECKS" in line_txt:
                continue
            violations.append({
                "rule": rule_id,
                "slug": RULES[rule_id]["slug"],
                "file": str(path),
                "line": line_no,
                "severity": sev,
                "message": msg,
                "snippet": line_txt[:120],
            })

    if path.suffix == ".py":
        violations.extend(_check_python_ast(path, text))

    return violations


def _collect_files(root: Path, include: list[str] | None = None) -> tuple[list[Path], bool]:
    if root.is_file():
        return [root], False
    files: list[Path] = []
    truncated = False
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if not p.is_file() or p.suffix not in SCAN_EXTS:
            continue
        if not _is_within_root(p, root):
            continue
        if include:
            rel = str(p.relative_to(root))
            if not any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p.name, pat) for pat in include):
                continue
        files.append(p)
        if len(files) >= MAX_FILES:
            truncated = True
            break
    return files, truncated


def check_path(target: Path, *, strict: bool = False) -> dict[str, Any]:
    """Audit a file or directory and return a structured score + violation report."""
    started = time.monotonic()
    resolved = target.resolve()
    if not resolved.exists():
        return {
            "ok": False,
            "target": str(target),
            "files_scanned": 0,
            "score": 0,
            "summary": "Path does not exist",
            "counts": {"CRITICAL": 1, "HIGH": 0, "MEDIUM": 0},
            "violations": [{
                "rule": "CG010",
                "slug": "missing-path",
                "file": str(target),
                "line": 1,
                "severity": "CRITICAL",
                "message": f"Target path not found: {target}",
            }],
        }

    files, truncated = _collect_files(resolved)
    violations: list[dict[str, Any]] = []
    timed_out = False
    for f in files:
        if time.monotonic() - started > MAX_SCAN_SECONDS:
            timed_out = True
            break
        violations.extend(check_file(f))

    crit = sum(1 for v in violations if v["severity"] == "CRITICAL")
    high = sum(1 for v in violations if v["severity"] == "HIGH")
    med = sum(1 for v in violations if v["severity"] == "MEDIUM")
    score = max(0, 100 - crit * 40 - high * 15 - med * 5)
    ok = (crit == 0 and high == 0 and (not strict or med == 0)) and not timed_out
    summary = (
        f"PASS: {len(files)} file(s), 0 blocking violations (score {score}/100)"
        if ok
        else f"FAIL: {len(violations)} violation(s) across {len(files)} file(s) (score {score}/100)"
    )
    return {
        "ok": ok,
        "target": str(target),
        "files_scanned": len(files),
        "truncated": truncated,
        "timed_out": timed_out,
        "score": score,
        "counts": {"CRITICAL": crit, "HIGH": high, "MEDIUM": med},
        "violations": violations,
        "summary": summary,
    }


def _has_contract_decorator(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in node.decorator_list:
        if isinstance(dec, ast.Call):
            fn = dec.func
            if isinstance(fn, ast.Name) and fn.id == "contract":
                return True
            if isinstance(fn, ast.Attribute) and fn.attr == "contract":
                return True
    return False


def scan_repo(root: Path, include: list[str] | None = None) -> dict[str, Any]:
    """Inventory Python functions guarded with @contract vs unguarded public functions."""
    resolved = root.resolve()
    files, _ = _collect_files(resolved, include=include)
    py_files = [f for f in files if f.suffix == ".py"]

    guarded: list[str] = []
    unguarded: list[str] = []
    for f in py_files:
        if f.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"), filename=str(f))
        except SyntaxError:
            continue
        rel = str(f.relative_to(resolved)) if resolved.is_dir() else f.name
        is_test_file = f.name.startswith("test_") or "tests" in f.parts
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("_") or is_test_file:
                    continue
                fq = f"{rel}:{node.name}"
                if _has_contract_decorator(node):
                    guarded.append(fq)
                else:
                    unguarded.append(fq)

    return {
        "root": str(root),
        "files": len(py_files),
        "contracts": len(guarded),
        "guarded_functions": guarded,
        "unguarded": unguarded,
    }
