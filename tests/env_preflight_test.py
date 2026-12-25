"""Unit and wiring tests for the stateless env_preflight.py PreToolUse hook."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/quota-orchestrator"
CANONICAL_SCRIPT = PLUGIN / "scripts/env_preflight.py"
ANTIGRAVITY_SCRIPT = ROOT / "scripts/env_preflight.py"


def load_preflight():
    spec = importlib.util.spec_from_file_location("qo_env_preflight", CANONICAL_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


preflight = load_preflight()


class ProbeTempDirTest(unittest.TestCase):
    def test_probe_succeeds_and_leaves_no_temp_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = list(root.iterdir())
            report = preflight.probe_temp_dir(temp_root=root, cwd=ROOT)
            self.assertTrue(report["ok"])
            self.assertIsNone(report["step"])
            self.assertIsNone(report["error"])
            self.assertEqual(report["temp_dir"], str(root))
            self.assertTrue(report["outside_cwd"])
            self.assertEqual(list(root.iterdir()), before)

    def test_probe_inside_cwd_reports_outside_cwd_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            inner = workspace / "tmp"
            inner.mkdir()
            report = preflight.probe_temp_dir(temp_root=inner, cwd=workspace)
            self.assertTrue(report["ok"])
            self.assertFalse(report["outside_cwd"])

    def test_probe_reports_each_failing_step_without_touching_cwd(self):
        denied = PermissionError(13, "Accès refusé")
        for step in ("mkdtemp", "write", "read", "list", "unlink", "rmdir"):
            with self.subTest(step=step), tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as ws:
                tmp_path = Path(tmp)
                ws_path = Path(ws)
                ws_before = list(ws_path.iterdir())

                if step == "mkdtemp":
                    ctx = patch.object(preflight.tempfile, "mkdtemp", side_effect=denied)
                elif step == "write":
                    ctx = patch.object(Path, "write_text", side_effect=denied)
                elif step == "read":
                    ctx = patch.object(Path, "read_text", side_effect=denied)
                elif step == "list":
                    ctx = patch.object(Path, "iterdir", side_effect=denied)
                elif step == "unlink":
                    ctx = patch.object(Path, "unlink", side_effect=denied)
                else:
                    ctx = patch.object(Path, "rmdir", side_effect=denied)

                with ctx:
                    report = preflight.probe_temp_dir(temp_root=tmp_path, cwd=ws_path)

                self.assertFalse(report["ok"])
                self.assertEqual(report["step"], step)
                self.assertEqual(report["temp_dir"], str(tmp_path))
                self.assertIn("PermissionError", report["error"])
                self.assertEqual(list(ws_path.iterdir()), ws_before)
                # Ensure simulated rmdir failure doesn't leak leftover directories.
                if step == "rmdir":
                    for leftover in tmp_path.glob("qo-preflight-*"):
                        leftover.rmdir()

    def test_format_failure_is_single_line_and_includes_key_facts(self):
        report = {
            "ok": False,
            "temp_dir": r"C:\temp",
            "step": "write",
            "error": "PermissionError - WinError 5 - Accès refusé",
            "env": {"TEMP": r"C:\temp", "TMP": r"C:\temp"},
            "outside_cwd": True,
        }
        message = preflight.format_failure(report)
        self.assertNotIn("\n", message)
        for expected in (
            "write",
            r"C:\temp",
            "hors du workspace courant",
            r"TEMP=C:\temp",
            r"TMP=C:\temp",
            "PermissionError - WinError 5 - Accès refusé",
        ):
            self.assertIn(expected, message)


class TestCommandDetectionTest(unittest.TestCase):
    def test_positive_commands(self):
        positives = [
            "python -m unittest discover -s tests -p '*_test.py'",
            "python3 -B -m unittest tests/env_preflight_test.py",
            r'& "C:\Python313\python.exe" -m pytest -q',
            "py -3.13 -m pytest",
            "pytest tests/",
            "py.test -k smoke",
            "python test_install.py",
            r"python .\tests\env_preflight_test.py",
            "python scripts/foo_test.py",
            "uv run pytest",
            "poetry run python -m unittest",
            "FOO=1 timeout 30 pytest",
            "npm test",
            "pnpm t",
            "yarn run test:unit",
            "bun run test-all",
            "npx vitest run",
            "jest --watchAll=false",
            "cargo test --workspace",
            "cargo nextest run",
            "go test ./...",
            "dotnet test",
            "playwright test",
            "mix test",
            "mvn -q clean test",
            "./gradlew check test",
            "git status; python -m unittest",
            "echo ok && npm test",
            "true || pytest",
        ]
        for command in positives:
            with self.subTest(command=command):
                self.assertTrue(preflight.is_test_command(command))

    def test_negative_commands(self):
        negatives = [
            "",
            "git status -sb",
            'git commit -m "fix pytest detection"',
            "rg unittest scripts/",
            "Select-String -Path README.md -Pattern pytest",
            'python -c "print(\'unittest\')"',
            "python scripts/build_antigravity_bundle.py --check",
            'echo "npm test"',
            "cat tests/env_preflight_test.py",
            "npm run build",
            "cargo build --release",
            "go build ./...",
        ]
        for command in negatives:
            with self.subTest(command=command):
                self.assertFalse(preflight.is_test_command(command))


class HookProtocolAndCliTest(unittest.TestCase):
    def _run_script(self, stdin_text: str, env_extra: dict[str, str] | None = None, args: list[str] | None = None):
        env = {**os.environ, **(env_extra or {})}
        return subprocess.run(
            [sys.executable, str(CANONICAL_SCRIPT), *(args or [])],
            input=stdin_text,
            text=True,
            encoding="utf-8",
            capture_output=True,
            env=env,
            timeout=10,
            check=False,
        )

    def test_non_test_command_skips_probe(self):
        called = False

        def boom(**_):
            nonlocal called
            called = True
            return {"ok": False}

        for event, expected in [
            ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}, {"decision": "allow"}),
            ({"tool_name": "exec_command", "tool_input": {"cmd": "git status"}}, None),
            ({"tool_name": "Bash", "tool_input": {"command": "git status"}}, None),
        ]:
            with self.subTest(event=event):
                self.assertEqual(preflight.evaluate(event, probe_fn=boom), expected)
        self.assertFalse(called)

    def test_opt_out_env_var_skips_probe(self):
        called = False

        def boom(**_):
            nonlocal called
            called = True
            return {"ok": False}

        with patch.dict(os.environ, {preflight.DISABLE_ENV_VAR: "1"}):
            res = preflight.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": "pytest"}}},
                probe_fn=boom,
            )
        self.assertEqual(res, {"decision": "allow"})
        self.assertFalse(called)

    def test_evaluate_failure_shapes_for_all_three_hosts(self):
        failing = {
            "ok": False,
            "temp_dir": r"C:\temp",
            "step": "write",
            "error": "PermissionError - WinError 5 - Accès refusé",
            "env": {"TEMP": r"C:\temp"},
            "outside_cwd": True,
        }
        agy = preflight.evaluate(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python -m unittest"}}},
            probe_fn=lambda **_: failing,
        )
        self.assertEqual(agy["decision"], "deny")
        self.assertIn("write", agy["reason"])

        for event in [
            {"tool_name": "exec_command", "tool_input": {"cmd": "pytest"}},
            {"tool_name": "Bash", "tool_input": {"command": "npm test"}},
        ]:
            with self.subTest(event=event):
                out = preflight.evaluate(event, probe_fn=lambda **_: failing)
                hook_out = out["hookSpecificOutput"]
                self.assertEqual(hook_out["hookEventName"], "PreToolUse")
                self.assertEqual(hook_out["permissionDecision"], "deny")
                self.assertIn("write", hook_out["permissionDecisionReason"])

    def test_subprocess_hooks_allow_on_healthy_temp_dir(self):
        for event, expect_allow_json in [
            ({"toolCall": {"name": "run_command", "args": {"CommandLine": "python -m unittest"}}}, True),
            ({"tool_name": "exec_command", "tool_input": {"cmd": "pytest"}}, False),
            ({"tool_name": "Bash", "tool_input": {"command": "npm test"}}, False),
        ]:
            with self.subTest(event=event):
                proc = self._run_script(json.dumps(event))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(proc.stderr, "")
                if expect_allow_json:
                    self.assertEqual(json.loads(proc.stdout), {"decision": "allow"})
                else:
                    self.assertEqual(proc.stdout, "")

    def test_main_hook_failure_emits_deny_payload(self):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "pytest"}})
        stdout = io.StringIO()
        denied = PermissionError(13, "Accès refusé")
        with (
            patch.object(sys, "stdin", io.StringIO(payload)),
            patch.object(sys, "stdout", stdout),
            patch.object(preflight.tempfile, "mkdtemp", side_effect=denied),
        ):
            code = preflight.main([])
        self.assertEqual(code, 0)
        parsed = json.loads(stdout.getvalue())
        self.assertEqual(parsed["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("mkdtemp", parsed["hookSpecificOutput"]["permissionDecisionReason"])

    def test_subprocess_invalid_and_empty_stdin_fail_open(self):
        for raw in ("", "   ", "{bad json", "[]"):
            with self.subTest(raw=raw):
                proc = self._run_script(raw)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotIn("deny", proc.stdout)

    def test_cli_check_json_success_and_failure(self):
        ok_proc = self._run_script("", args=["--check", "--json"])
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
        ok_data = json.loads(ok_proc.stdout)
        self.assertTrue(ok_data["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            not_a_dir = Path(tmp) / "file.txt"
            not_a_dir.write_text("x", encoding="utf-8")
            fail_proc = self._run_script("", args=["--temp-dir", str(not_a_dir), "--cwd", str(ROOT), "--json"])
            self.assertEqual(fail_proc.returncode, 1)
            fail_data = json.loads(fail_proc.stdout)
            self.assertFalse(fail_data["ok"])
            self.assertEqual(fail_data["step"], "mkdtemp")
            self.assertTrue(fail_data["outside_cwd"])

    def test_parity_and_hook_wiring(self):
        self.assertEqual(CANONICAL_SCRIPT.read_bytes(), ANTIGRAVITY_SCRIPT.read_bytes())

        agy_hooks = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))
        agy_preflight = agy_hooks["quota-orchestrator-env-preflight"]
        self.assertTrue(agy_preflight["enabled"])
        self.assertEqual(agy_preflight["PreToolUse"][0]["matcher"], "run_command")
        self.assertIn("env_preflight.py", agy_preflight["PreToolUse"][0]["hooks"][0]["command"])

        codex_hooks = json.loads((PLUGIN / "hooks/codex-hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(len(codex_hooks["PreToolUse"]), 2)
        self.assertIn("check_delegation.py", codex_hooks["PreToolUse"][0]["hooks"][0]["command"])
        self.assertIn("env_preflight.py", codex_hooks["PreToolUse"][1]["hooks"][0]["command"])

        claude_manifest = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        claude_pre = claude_manifest["hooks"]["PreToolUse"][0]
        self.assertEqual(claude_pre["matcher"], "Bash")
        self.assertEqual(claude_pre["hooks"][0]["command"], 'python "${CLAUDE_PLUGIN_ROOT}/scripts/env_preflight.py"')


if __name__ == "__main__":
    unittest.main()
