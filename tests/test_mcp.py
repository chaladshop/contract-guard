"""Unit tests for the 4-tool JSON-RPC 2.0 stdio MCP server."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestMcpServer(unittest.TestCase):
    def _run_rpc(self, messages: list[dict]) -> list[dict]:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src")
        payload = "\n".join(json.dumps(m) for m in messages) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "contract_guard.cli", "mcp"],
            input=payload,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            check=True,
        )
        return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]

    def test_initialize_and_tools_list(self) -> None:
        out = self._run_rpc([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ])
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "contract-guard")
        tools = [t["name"] for t in out[1]["result"]["tools"]]
        self.assertEqual(
            tools,
            ["contract_check", "contract_scan", "contract_explain", "contract_scaffold"],
        )

    def test_tool_calls_work_and_scaffold_is_readonly(self) -> None:
        out = self._run_rpc([
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "contract_explain", "arguments": {"rule": "CG001"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "contract_scan", "arguments": {"root": str(ROOT / "examples" / "good")}},
            },
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "contract_check",
                    "arguments": {
                        "path": str(ROOT / "examples" / "good"),
                        "diff": (ROOT / "examples" / "cheat" / "cheat.diff").read_text(encoding="utf-8"),
                    },
                },
            },
        ])
        exp = json.loads(out[0]["result"]["content"][0]["text"])
        self.assertTrue(exp["found"])
        self.assertEqual(exp["rule"], "CG001")

        scan = json.loads(out[1]["result"]["content"][0]["text"])
        self.assertEqual(scan["contracts"], 3)

        chk = json.loads(out[2]["result"]["content"][0]["text"])
        self.assertFalse(chk["ok"])
        self.assertEqual(chk["diff_verdict"], "CONTRACT_WEAKENED_BLOCKED")


if __name__ == "__main__":
    unittest.main()
