"""contract-guard — Rattle-inspired runtime contracts & AI anti-cheat CI/MCP gate."""
from __future__ import annotations

from .ast_gate import RULES, check_file, check_path, scan_repo
from .decorators import ContractViolation, contract, registered_contracts
from .diff_gate import check_git_diff, check_unified_diff
from .report import explain_rule, format_sarif, format_text, scaffold_contract

VERSION = "1.0.0"

__all__ = [
    "VERSION",
    "RULES",
    "ContractViolation",
    "contract",
    "registered_contracts",
    "check_file",
    "check_path",
    "scan_repo",
    "check_git_diff",
    "check_unified_diff",
    "explain_rule",
    "format_sarif",
    "format_text",
    "scaffold_contract",
]
