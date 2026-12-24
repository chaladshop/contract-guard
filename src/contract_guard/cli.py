"""CLI entrypoint for contract-guard (check, scan, explain, scaffold, mcp, self-test)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import VERSION
from .ast_gate import check_path, scan_repo
from .decorators import ContractViolation, contract
from .diff_gate import check_git_diff, check_unified_diff
from .mcp_server import serve_stdio
from .report import explain_rule, format_sarif, format_text, scaffold_contract


def run_self_test() -> dict:
    @contract(
        requires=lambda items, idx: isinstance(items, list) and 0 <= idx < len(items),
        ensures=lambda res: res is not None,
    )
    def safe_at(items: list[str], idx: int) -> str:
        return items[idx]

    if safe_at(["alpha", "beta"], 1) != "beta":
        raise RuntimeError("valid contract path failed")

    caught_req = False
    try:
        safe_at(["alpha", "beta"], 9)
    except ContractViolation:
        caught_req = True
    if not caught_req:
        raise RuntimeError("requires contract did not fail closed")

    @contract(ensures=lambda res: res >= 0)
    def balance(val: int) -> int:
        return val

    caught_ens = False
    try:
        balance(-5)
    except ContractViolation:
        caught_ens = True
    if not caught_ens:
        raise RuntimeError("ensures contract did not fail closed")

    return {"ok": True, "version": VERSION, "checks": "3/3 PASS (valid + requires + ensures)"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="contract-guard",
        description="Stop AI agents breaking code contracts in CI (MIT CLI + stdio MCP).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="Run static AST & optional diff anti-cheat gate")
    p_check.add_argument("path", nargs="?", default=".", help="File or directory to audit")
    p_check.add_argument("--diff", default=None, help="Git base ref (e.g. HEAD~1) or path to .diff file")
    p_check.add_argument("--strict", action="store_true", help="Fail on MEDIUM findings as well")
    p_check.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report")
    p_check.add_argument("--sarif", action="store_true", help="Emit SARIF 2.1.0 JSON report")

    p_scan = sub.add_parser("scan", help="Inventory @contract coverage across Python files")
    p_scan.add_argument("root", nargs="?", default=".", help="Repository root directory")
    p_scan.add_argument("--include", action="append", default=None, help="Glob filter (repeatable)")
    p_scan.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_exp = sub.add_parser("explain", help="Explain a CG rule ID or slug with fix example")
    p_exp.add_argument("rule", help="Rule ID (e.g. CG001) or slug (e.g. weakened-assertion)")
    p_exp.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_scaf = sub.add_parser("scaffold", help="Generate a @contract decorator diff for a function")
    p_scaf.add_argument("path", help="Python file path")
    p_scaf.add_argument("function", help="Function name")
    p_scaf.add_argument("--apply", action="store_true", help="Write the generated decorator to disk")
    p_scaf.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    sub.add_parser("mcp", help="Run stdio JSON-RPC 2.0 MCP server")
    sub.add_parser("self-test", help="Verify runtime @contract requires/ensures fail-closed gates")
    sub.add_parser("version", help="Print contract-guard version")

    args = parser.parse_args(argv)

    if args.cmd == "version":
        print(VERSION)
        return 0

    if args.cmd == "mcp":
        return serve_stdio()

    if args.cmd == "self-test":
        res = run_self_test()
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "check":
        target = Path(args.path)
        report = check_path(target, strict=args.strict)
        if args.diff:
            diff_cand = Path(args.diff)
            if diff_cand.is_file():
                diff_rep = check_unified_diff(diff_cand.read_text(encoding="utf-8", errors="ignore"))
            else:
                repo_dir = target if target.is_dir() else target.parent
                diff_rep = check_git_diff(repo_dir, base=args.diff)
            report["violations"] = list(report["violations"]) + list(diff_rep["violations"])
            report["diff"] = {
                "verdict": diff_rep.get("verdict"),
                "removed_asserts": diff_rep.get("removed_asserts", 0),
                "added_asserts": diff_rep.get("added_asserts", 0),
                "deleted_tests": diff_rep.get("deleted_tests", []),
            }
            report["ok"] = bool(report["ok"] and diff_rep["ok"])
            if not diff_rep["ok"]:
                report["score"] = max(0, report["score"] - 25)
            report["summary"] = f"{report['summary']} | {diff_rep['summary']}"

        if args.sarif:
            print(json.dumps(format_sarif(report, version=VERSION), indent=2))
        elif args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_text(report))
        return 0 if report["ok"] else 1

    if args.cmd == "scan":
        res = scan_repo(Path(args.root), include=args.include)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"Scanned {res['files']} Python file(s): {res['contracts']} guarded, {len(res['unguarded'])} unguarded")
            for fn in res["guarded_functions"]:
                print(f"  [GUARDED]   {fn}")
            for fn in res["unguarded"]:
                print(f"  [UNGUARDED] {fn}")
        return 0

    if args.cmd == "explain":
        res = explain_rule(args.rule)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            if not res.get("found"):
                print(res["why"])
                return 1
            print(f"{res['rule']} ({res['slug']}) [{res['severity']}] — {res['title']}")
            print(f"Why: {res['why']}")
            print(f"Fix: {res['fix_example']}")
        return 0 if res.get("found") else 1

    if args.cmd == "scaffold":
        res = scaffold_contract(Path(args.path), args.function, apply=args.apply)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            if not res.get("ok"):
                print(res.get("error", "Scaffold failed"), file=sys.stderr)
                return 1
            print(res["patch"], end="")
            if res["applied"]:
                print(f"\nApplied @contract to {args.path}:{args.function}", file=sys.stderr)
        return 0 if res.get("ok") else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
