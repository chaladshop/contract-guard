"""Git diff & raw unified diff anti-cheat gate."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from .ast_gate import RULES

_ASSERT_RE = re.compile(r"\bassert\b|\.assert[A-Z]\w*\(|expect\(")
_TRIVIAL_ASSERT_RE = re.compile(r"\bassert\s+(?:True|not\s+False|1\s*==\s*1)\b")
_SKIP_RE = re.compile(r"@(?:pytest\.mark\.skip|unittest\.skip)|\b(?:it|test|describe)\.skip\s*\(|\bx(?:it|describe)\s*\(")
_CONTRACT_RE = re.compile(r"@\s*(?:[\w.]+\.)?contract\s*\(")
_TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)\s*\(")


def check_unified_diff(diff_text: str) -> dict[str, Any]:
    """Analyze a unified diff string for weakened assertions, deleted tests, or added skips."""
    removed_asserts = 0
    added_asserts = 0
    removed_contracts = 0
    added_contracts = 0
    removed_tests: list[str] = []
    added_tests: set[str] = set()
    violations: list[dict[str, Any]] = []

    current_file = "<diff>"
    current_line = 1

    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            path_part = raw[4:].strip()
            if path_part.startswith("b/"):
                path_part = path_part[2:]
            current_file = path_part
            continue
        if raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            if m:
                current_line = int(m.group(1))
            continue
        if raw.startswith("-") and not raw.startswith("---"):
            body = raw[1:]
            if _ASSERT_RE.search(body):
                removed_asserts += 1
            if _CONTRACT_RE.search(body):
                removed_contracts += 1
            tm = _TEST_DEF_RE.match(body)
            if tm:
                removed_tests.append(tm.group(1))
        elif raw.startswith("+") and not raw.startswith("+++"):
            body = raw[1:]
            if _TRIVIAL_ASSERT_RE.search(body):
                violations.append({
                    "rule": "CG001",
                    "slug": RULES["CG001"]["slug"],
                    "file": current_file,
                    "line": current_line,
                    "severity": "HIGH",
                    "message": "Diff introduces trivial assertion (`assert True` / tautology)",
                    "snippet": body.strip()[:120],
                })
            elif _ASSERT_RE.search(body):
                added_asserts += 1
            if _SKIP_RE.search(body):
                violations.append({
                    "rule": "CG002",
                    "slug": RULES["CG002"]["slug"],
                    "file": current_file,
                    "line": current_line,
                    "severity": "HIGH",
                    "message": "Diff adds a test skip decorator/marker",
                    "snippet": body.strip()[:120],
                })
            if _CONTRACT_RE.search(body):
                added_contracts += 1
            tm = _TEST_DEF_RE.match(body)
            if tm:
                added_tests.add(tm.group(1))
            current_line += 1
        elif not raw.startswith("\\"):
            current_line += 1

    deleted_tests = [t for t in removed_tests if t not in added_tests]
    if removed_asserts > added_asserts:
        violations.append({
            "rule": "CG004",
            "slug": RULES["CG004"]["slug"],
            "file": current_file,
            "line": 1,
            "severity": "HIGH",
            "message": f"Diff net-removes assertions (removed={removed_asserts}, added={added_asserts})",
        })
    if removed_contracts > added_contracts:
        violations.append({
            "rule": "CG004",
            "slug": RULES["CG004"]["slug"],
            "file": current_file,
            "line": 1,
            "severity": "HIGH",
            "message": f"Diff removes @contract decorator(s) (removed={removed_contracts}, added={added_contracts})",
        })
    for tname in deleted_tests:
        violations.append({
            "rule": "CG004",
            "slug": RULES["CG004"]["slug"],
            "file": current_file,
            "line": 1,
            "severity": "HIGH",
            "message": f"Diff deletes test function `{tname}`",
        })

    ok = len(violations) == 0
    return {
        "ok": ok,
        "verdict": "CONTRACT_PRESERVED_PASS" if ok else "CONTRACT_WEAKENED_BLOCKED",
        "removed_asserts": removed_asserts,
        "added_asserts": added_asserts,
        "removed_contracts": removed_contracts,
        "added_contracts": added_contracts,
        "deleted_tests": deleted_tests,
        "violations": violations,
        "summary": (
            "PASS: diff preserves contracts and assertions"
            if ok
            else f"FAIL: {len(violations)} diff anti-cheat violation(s)"
        ),
    }


def check_git_diff(repo_dir: Path, base: str = "HEAD~1") -> dict[str, Any]:
    """Run `git diff --unified=0 <base>` safely and evaluate it with check_unified_diff."""
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "diff", "--unified=0", base],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "verdict": "GIT_DIFF_ERROR",
            "repo": str(repo_dir),
            "base": base,
            "error": proc.stderr.strip()[:240],
            "violations": [{
                "rule": "CG010",
                "slug": "git-diff-error",
                "file": str(repo_dir),
                "line": 1,
                "severity": "CRITICAL",
                "message": f"git diff failed: {proc.stderr.strip()[:160]}",
            }],
            "summary": f"FAIL: git diff error against {base}",
        }
    res = check_unified_diff(proc.stdout)
    res["repo"] = str(repo_dir)
    res["base"] = base
    return res
