"""Exercise the shared mission and response contract without provider accounts."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SCRIPT = (Path(__file__).resolve().parents[1]
          / "plugins/quota-orchestrator/scripts/delegate_external.py")
MODULE = runpy.run_path(str(SCRIPT))
delegate = MODULE["delegate"]
classify_failure = MODULE["classify_failure"]
get_health_status = MODULE["get_health_status"]
reset_health = MODULE["reset_health"]
executable_command = MODULE["executable_command"]
list_models = MODULE["list_models"]
parse_fallback = MODULE["parse_fallback"]
main = MODULE["main"]


class ExternalDelegation(unittest.TestCase):
    def setUp(self):
        self._health_dir = tempfile.TemporaryDirectory()
        self._health_file = Path(self._health_dir.name) / "cli-health.json"
        self._env_patch = patch.dict(os.environ, {"QUOTA_ORCHESTRATOR_HEALTH_FILE": str(self._health_file), "MISTRAL_API_KEY": ""})
        self._env_patch.start()

    def tearDown(self):
        self._env_patch.stop()
        self._health_dir.cleanup()

    def test_vibe_role_policy(self):
        with patch("subprocess.run") as run:
            for options in ({}, {"role": "other"}, {"role": "security_auditor", "mode": "write"},
                            {"role": "security_auditor", "model": "other"},
                            {"role": "security_auditor", "effort": "high"},
                            {"role": "security_auditor", "fallbacks": ["codex"]},
                            {"role": "security_auditor", "auto_fallback": True}):
                self.assertEqual(delegate("vibe", "test", **options)["status"], "excluded")
            run.assert_not_called()

    def test_vibe_native_auth_and_text(self):
        events = [{"type": "message", "role": "user"}, {"type": "reasoning"},
                  {"type": "message", "role": "assistant", "generationStatus": "completed",
                   "outcome": {"type": "committed"}, "content": [{"type": "text", "text": "OK"}]}]

        def fake_cli(command, **kwargs):
            self.assertIn("--model=mistral-5-nano", command)
            self.assertEqual(command[command.index("--approval-policy") + 1], "ask")
            self.assertEqual(command[command.index("--disabled-tools") + 1], "*")
            self.assertEqual(command[command.index("--workdir") + 1], kwargs["cwd"])
            self.assertNotEqual(Path(kwargs["cwd"]), Path.cwd())
            self.assertEqual(kwargs["env"]["VIBE_HOME"], "native-home")
            self.assertTrue(kwargs["input"].endswith("/audit"))
            return SimpleNamespace(returncode=0, stdout=json.dumps(events), stderr="")

        with patch.dict(os.environ, {"VIBE_HOME": "native-home"}), patch.dict(
                delegate.__globals__, {"executable_command": lambda name: [name]}), patch(
                "subprocess.run", side_effect=fake_cli):
            os.environ.pop("MISTRAL_API_KEY", None)
            result = delegate("vibe", "/audit", role="security_auditor")
            self.assertEqual(result, {"provider": "vibe", "model": "mistral-5-nano",
                                      "role": "security_auditor", "status": "ok", "response": "OK"})
            events.insert(1, {"type": "tool_call"})
            self.assertEqual(delegate("vibe", "/audit", role="security_auditor")["status"], "failed")

    def test_vibe_quota_cooldown(self):
        with patch.dict(delegate.__globals__, {"executable_command": lambda name: [name]}), patch(
                "subprocess.run", return_value=SimpleNamespace(
                    returncode=2, stdout="", stderr="HTTP 429 quota exceeded")) as run:
            result = delegate("vibe", "test", role="security_auditor")
            self.assertEqual(result["failure_class"], "quota_exhausted")
            delegate("vibe", "test", role="security_auditor")
            run.assert_called_once()

    def test_local_candidates(self):
        with patch("subprocess.run") as run, patch.dict(main.__globals__, {
            "executable_command": lambda name: None if name == "agy" else [name],
        }):
            def discover(*flags):
                output = io.StringIO()
                with patch.object(sys, "argv", ["delegate", "--candidates", "codex", *flags]), redirect_stdout(output):
                    self.assertEqual(main(), 0)
                return json.loads(output.getvalue())["candidates"]

            with patch.dict(os.environ, {"MISTRAL_API_KEY": "fake"}):
                self.assertIn("vibe", discover())
                self.assertNotIn("vibe", discover("--candidates", "vibe"))
            self.assertEqual(discover(), ["vibe", "claude", "grok"])
            self.assertEqual(discover("--candidates", "vibe"), ["codex", "claude", "grok"])
            self.assertEqual(discover("--candidates", "vibe", "--allow-provider", "codex"), ["codex"])
            with self.assertRaises(ValueError):
                parse_fallback("vibe")
            self.assertEqual(discover("--allow-provider", "grok", "--exclude-provider", "grok"), [])
            self.assertEqual(discover("--allow-provider", "claude"), ["claude"])
            MODULE["_record_cooldown"]({}, "claude", None, "quota_exhausted", "provider", "private text",
                                       MODULE["time"].time())
            self.assertNotIn("private text", self._health_file.read_text())
            self.assertEqual(discover(), ["vibe", "grok"])
            with patch.dict(os.environ, {"QUOTA_ORCHESTRATOR_CHILD": "1"}):
                self.assertEqual(discover(), [])
                self.assertEqual(delegate("claude", "mission")["status"], "excluded")
            run.assert_not_called()

    def test_context_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            fake_cli = Path(directory) / "fake_cli.py"
            fake_cli.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "import os\n"
                "assert os.environ['QUOTA_ORCHESTRATOR_CHILD'] == '1'\n"
                "args = sys.argv[1:]\n"
                "stdin = sys.stdin.buffer.read().decode('utf-8').replace('\\r\\n', '\\n')\n"
                "result = {'args': args, 'stdin': stdin}\n"
                "if '--prompt-file' in args:\n"
                "    prompt = Path(args[args.index('--prompt-file') + 1])\n"
                "    result['file'] = prompt.read_bytes().decode('utf-8')\n"
                "if '-o' in args:\n"
                "    output = Path(args[args.index('-o') + 1])\n"
                "    output.write_text(json.dumps(result), encoding='utf-8')\n"
                "    print('Progress noise')\n"
                "else:\n"
                "    print(json.dumps(result))\n",
                encoding="utf-8",
            )
            mission = '/help\nEntrée avec "guillemets" et $(literal)'
            long_mission = mission + "\n" + "é" * 40_000
            for provider in ("codex", "claude", "grok", "agy"):
                with self.subTest(provider=provider), patch.dict(
                    delegate.__globals__,
                    executable_command=lambda _: [sys.executable, str(fake_cli)],
                ):
                    prompt = mission if provider == "agy" else long_mission
                    result = delegate(provider, prompt, "model-id", "high", 5)
                    self.assertEqual(result["status"], "ok", result)
                    captured = json.loads(result["response"])
                    args = captured["args"]
                    self.assertIn("--model=model-id", args)
                    if provider == "codex":
                        self.assertEqual(args[:5], [
                            "exec", "--sandbox", "read-only", "--color", "never",
                        ])
                        self.assertNotIn("--ephemeral", args)
                        self.assertIn("--skip-git-repo-check", args)
                        self.assertEqual(args[args.index("-c") + 1], 'model_reasoning_effort="high"')
                        self.assertEqual(args[-1], "-")
                        self.assertEqual(captured["stdin"], prompt)
                        self.assertFalse(Path(args[args.index("-o") + 1]).parent.exists())
                    else:
                        self.assertIn("plan", args)
                        self.assertIn("--effort=high", args)
                    if provider == "claude":
                        self.assertIn("--disable-slash-commands", args)
                        self.assertIn("--print", args)
                        self.assertNotIn("--no-session-persistence", args)
                        self.assertEqual(captured["stdin"], prompt)
                    elif provider == "grok":
                        self.assertEqual(captured["file"], prompt)
                        self.assertFalse(Path(args[args.index("--prompt-file") + 1]).parent.exists())
                        self.assertEqual(captured["stdin"], "")
                    elif provider == "agy":
                        self.assertNotIn("--disable-slash-commands", args)
                        self.assertIn("--print-timeout=5s", args)
                        self.assertIn(f"--print=Mission:\n{prompt}", args)
                        self.assertEqual(captured["stdin"], "")
                    if provider != "agy":
                        self.assertFalse(any(prompt in arg for arg in args))

    def test_agy_modes_control_simulated_file_edit(self):
        target = Path(self._health_dir.name) / "probe.txt"
        target.write_text("original")

        def simulate_edit(cmd, **kwargs):
            self.assertIn("--sandbox", cmd)
            self.assertNotIn("--dangerously-skip-permissions", cmd)
            mode = cmd[cmd.index("--mode") + 1]
            warning = ""
            if "--disable-slash-commands" in cmd:
                warning = f"warning: --mode {mode} has no effect while slash command expansion is disabled."
                mode = None
            if mode != "plan":
                target.write_text("edited")
            return subprocess.CompletedProcess(cmd, 0, "done", warning)

        with patch.dict(delegate.__globals__, executable_command=lambda name: [name]), patch(
            "subprocess.run", side_effect=simulate_edit,
        ):
            for mode, expected in (("read", "original"), ("write", "edited")):
                with self.subTest(mode=mode):
                    result = delegate("agy", "Edit probe.txt", mode=mode)
                    self.assertEqual(target.read_text(), expected)
                    self.assertEqual(result["status"], "ok")

    def test_agy_ignored_mode_rejects_even_nonempty_output(self):
        for mode, flag in (("read", "plan"), ("write", "accept-edits")):
            warning = f"warning: --mode {flag} has no effect while slash command expansion is disabled."
            with self.subTest(mode=mode), patch.dict(delegate.__globals__, executable_command=lambda name: [name]), patch(
                "subprocess.run", return_value=subprocess.CompletedProcess(["agy"], 0, "done", warning),
            ):
                result = delegate("agy", "mission", mode=mode)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["stderr"], warning)

    def test_agy_headless_denial(self):
        denial = ('jetski: no output produced — a tool required the "command" permission '
                  'that headless mode cannot prompt for, so it was auto-denied.')
        stderr = denial + " Alternatively, re-run with --dangerously-skip-permissions."
        denied = subprocess.CompletedProcess(["agy"], 0, "", stderr)
        with patch.dict(delegate.__globals__, executable_command=lambda name: [name]), patch(
            "subprocess.run", return_value=denied,
        ) as run:
            result = delegate("agy", "git status")
            self.assertEqual(result["status"], "permission_denied")
            self.assertEqual(result["stderr"], denial)
            self.assertIn("permissions.allow", result["error"])
            self.assertNotIn("cooldown_seconds", result)
            self.assertFalse(self._health_file.exists())
            write = delegate("agy", "edit", mode="write", fallbacks=["claude"])
            self.assertTrue(write["workspace_uncertain"])
            self.assertEqual(run.call_count, 2)
            run.side_effect = [denied, subprocess.CompletedProcess(["claude"], 0, "ok", "")]
            read = delegate("agy", "git status", fallbacks=["claude"])
            self.assertTrue(read["fallback_used"])
            self.assertEqual(read["attempts"][0]["stderr"], denial)
            self.assertEqual(read["attempts"][0]["status"], "permission_denied")

    def test_empty_response_includes_bounded_stderr(self):
        for provider in ("agy", "claude", "codex", "grok"):
            stderr = "x" * 2500 + "diagnostic"
            with self.subTest(provider=provider), patch.dict(delegate.__globals__, executable_command=lambda name: [name]), patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([provider], 0, "  ", stderr),
            ):
                result = delegate(provider, "mission")
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["stderr"], stderr[-2000:])

    def test_write_mode_flags_for_all_providers(self):
        with tempfile.TemporaryDirectory() as directory:
            fake_cli = Path(directory) / "fake_cli.py"
            fake_cli.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "import os\n"
                "assert os.environ['QUOTA_ORCHESTRATOR_CHILD'] == '1'\n"
                "args = sys.argv[1:]\n"
                "if '-o' in args:\n"
                "    Path(args[args.index('-o') + 1]).write_text(json.dumps(args), encoding='utf-8')\n"
                "else:\n"
                "    print(json.dumps(args))\n",
                encoding="utf-8",
            )
            expected_mode_flag = {
                "codex": ("--sandbox", "workspace-write"),
                "claude": ("--permission-mode", "acceptEdits"),
                "grok": ("--permission-mode", "acceptEdits"),
                "agy": ("--mode", "accept-edits"),
            }
            for provider, (flag, value) in expected_mode_flag.items():
                with self.subTest(provider=provider), patch.dict(
                    delegate.__globals__,
                    executable_command=lambda _: [sys.executable, str(fake_cli)],
                ):
                    result = delegate(provider, "edit file", "m1", "high", 5, mode="write")
                    self.assertEqual(result["status"], "ok", result)
                    self.assertEqual(result["mode"], "write")
                    args = json.loads(result["response"])
                    idx = args.index(flag)
                    self.assertEqual(args[idx + 1], value)
                    for forbidden in (
                        "--yolo",
                        "--dangerously-bypass-approvals-and-sandbox",
                        "--dangerously-skip-permissions",
                        "bypassPermissions",
                        "--ephemeral",
                        "--no-session-persistence",
                    ):
                        self.assertNotIn(forbidden, args)

    def test_codex_falls_back_to_stdout_when_last_message_is_missing(self):
        completed = subprocess.CompletedProcess(["codex"], 0, " fallback \n", "")
        with patch.dict(delegate.__globals__, executable_command=lambda _: ["codex"]), patch(
            "subprocess.run", return_value=completed,
        ) as run:
            result = delegate("codex", "mission", None, None, 5)
            self.assertEqual(result, {"provider": "codex", "status": "ok", "response": "fallback"})
            args = run.call_args.args[0]
            self.assertFalse(Path(args[args.index("-o") + 1]).parent.exists())

    def test_reports_failures(self):
        with patch.dict(delegate.__globals__, executable_command=lambda _: None):
            self.assertEqual(delegate("agy", "mission", None, None, 1)["status"], "unavailable")
        with patch.dict(delegate.__globals__, executable_command=lambda _: ["agy"]):
            for error, status in (
                (FileNotFoundError("missing"), "unavailable"),
                (OSError("invalid executable"), "failed"),
                (subprocess.TimeoutExpired("agy", 2), "timeout"),
            ):
                with self.subTest(error=error), patch("subprocess.run", side_effect=error) as run:
                    self.assertEqual(delegate("agy", "mission", None, None, 1)["status"], status)
                    self.assertEqual(run.call_args.kwargs["timeout"], 2)
            with patch("subprocess.run", return_value=subprocess.CompletedProcess(
                ["agy"], 7, "", "Authentication failed",
            )):
                result = delegate("agy", "mission", None, None, 1)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["exit_code"], 7)
                self.assertEqual(result["error"], "Authentication failed")

    def test_list_models_and_check_models_for_agy_and_grok(self):
        agy_stdout = (
            "gemini-4-neon-high\tGemini 4 Neon (High)\n"
            "gemini-4-hydrogen-high\tGemini 4 Hydrogen (High)\n"
            "claude-opus-5-5-high\tClaude Opus 5.5 (High)\n"
            "claude-sonnet-5-5-high\tClaude Sonnet 5.5 (High)\n"
        )
        grok_stdout = (
            "You are logged in with grok.com.\n\n"
            "Default model: grok-4.7\n\n"
            "Available models:\n"
            "  * grok-4.7 (default)\n"
        )
        with patch.dict(list_models.__globals__, executable_command=lambda p: [p]):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess(["agy"], 0, agy_stdout, "")):
                agy_listing = list_models("agy", 5)
                self.assertEqual(agy_listing["status"], "ok")
                self.assertEqual(
                    agy_listing["models"],
                    [
                        "gemini-4-neon-high",
                        "gemini-4-hydrogen-high",
                        "claude-opus-5-5-high",
                        "claude-sonnet-5-5-high",
                    ],
                )
            with patch("subprocess.run", return_value=subprocess.CompletedProcess(["grok"], 0, grok_stdout, "")):
                grok_listing = list_models("grok", 5)
                self.assertEqual(grok_listing["status"], "ok")
                self.assertEqual(grok_listing["models"], ["grok-4.7"])

    def test_helium_routes_only_to_listed_efforts_with_explicit_fallback(self):
        fallback = "gemini-4-hydrogen-medium"
        for effort in ("low", "medium", "high", "xhigh"):
            target = f"gemini-helium-{effort}"
            for available in (True, False):
                with self.subTest(target=target, available=available):
                    listing = f"{fallback}\tGemini 4 Hydrogen (Medium)\n"
                    if available:
                        listing += f"{target}\tGemini Helium ({effort})\n"
                    missions = []

                    def fake_run(cmd, **kwargs):
                        if cmd == ["agy", "models"]:
                            return subprocess.CompletedProcess(cmd, 0, listing, "")
                        missions.append(cmd)
                        return subprocess.CompletedProcess(cmd, 0, "done", "")

                    with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
                        "subprocess.run", side_effect=fake_run,
                    ):
                        result = delegate(
                            "agy", "inspect", target, None, 5, check_models=True,
                            fallbacks=[f"agy:{fallback}"],
                        )
                    self.assertEqual(result["status"], "ok", result)
                    self.assertEqual(len(missions), 1)
                    self.assertIn(f"--model={target if available else fallback}", missions[0])
                    self.assertEqual(result.get("fallback_used", False), not available)

    def test_ordered_fallback_chain_and_paid_agy_bridge_detection(self):
        # Free agy account without claude-opus-5-5-high falls back to codex:gpt-6.2-sol:xhigh.
        free_agy_models = "gemini-4-hydrogen-high\tGemini 4 Hydrogen (High)\n"

        def fake_run(cmd, **kwargs):
            if cmd[:2] == ["claude", "--permission-mode"]:
                return subprocess.CompletedProcess(cmd, 1, "", "Model claude-fable-5-2 unavailable on plan")
            if cmd == ["agy", "models"]:
                return subprocess.CompletedProcess(cmd, 0, free_agy_models, "")
            if cmd[0] == "codex":
                out_idx = cmd.index("-o") + 1
                Path(cmd[out_idx]).write_text("Sol xhigh fallback response", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            raise AssertionError(f"Unexpected command: {cmd}")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_run,
        ):
            result = delegate(
                "claude",
                "arbitrate architecture",
                "claude-fable-5-2",
                "xhigh",
                5,
                fallbacks=["agy:claude-opus-5-5-high", "codex:gpt-6.2-sol:xhigh"],
                check_models=True,
            )
            self.assertEqual(result["status"], "ok", result)
            self.assertEqual(result["provider"], "codex")
            self.assertEqual(result["model"], "gpt-6.2-sol")
            self.assertEqual(result["effort"], "xhigh")
            self.assertTrue(result["fallback_used"])
            self.assertEqual(
                result["requested"],
                {"provider": "claude", "model": "claude-fable-5-2", "effort": "xhigh"},
            )
            self.assertEqual(len(result["attempts"]), 2)
            self.assertEqual(result["attempts"][0]["provider"], "claude")
            self.assertEqual(result["attempts"][0]["status"], "failed")
            self.assertEqual(result["attempts"][1]["provider"], "agy")
            self.assertEqual(result["attempts"][1]["status"], "unavailable")
            self.assertIn("claude-opus-5-5-high", result["attempts"][1]["error"])

    def test_timeout_stops_fallback_chain_immediately(self):
        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=subprocess.TimeoutExpired("claude", 5),
        ) as run:
            result = delegate(
                "claude",
                "long task",
                "opus",
                "high",
                5,
                fallbacks=["codex:gpt-6.2-sol:high"],
            )
            self.assertEqual(result["status"], "timeout")
            self.assertFalse(result["fallback_used"])
            self.assertEqual(run.call_count, 1)

    def test_windows_executable_precedes_shim(self):
        for provider in ("codex", "claude", "grok", "agy"):
            executable = f"C:/cli/{provider}.exe"
            with self.subTest(provider=provider), patch.dict(
                executable_command.__globals__, os=SimpleNamespace(name="nt"),
            ), patch("shutil.which", return_value=executable) as which:
                self.assertEqual(executable_command(provider), [executable])
                which.assert_called_once_with(f"{provider}.exe")

    def test_windows_npm_entry_points(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            executable_command.__globals__, os=SimpleNamespace(name="nt"),
        ):
            shim_dir = Path(directory)
            node = shim_dir / "node.exe"
            for provider, relative in (
                ("codex", "@openai/codex/bin/codex.js"),
                ("claude", "@anthropic-ai/claude-code/bin/claude.exe"),
                ("grok", "@xai-official/grok/bin/grok"),
            ):
                with self.subTest(provider=provider):
                    shim = shim_dir / f"{provider}.cmd"
                    entry = shim_dir / "node_modules" / relative
                    entry.parent.mkdir(parents=True)
                    entry.touch()
                    found = {shim.name: str(shim), "node.exe": "C:/path/node.exe"}
                    with patch("shutil.which", side_effect=found.get):
                        expected = [str(entry)] if provider == "claude" else [
                            "C:/path/node.exe", str(entry),
                        ]
                        self.assertEqual(executable_command(provider), expected)
                        if provider != "claude":
                            with patch.dict(found, {"node.exe": None}):
                                self.assertIsNone(executable_command(provider))
                            node.touch()
                            self.assertEqual(executable_command(provider), [str(node), str(entry)])
                            node.unlink()
                        entry.unlink()
                        self.assertIsNone(executable_command(provider))

    def test_main_rejects_invalid_mission_and_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mission.txt"
            for content, timeout, message in (
                ("", "5", "nonempty UTF-8"),
                ("mission\0", "5", "without NUL"),
                ("mission", "0", "--timeout must be positive"),
                ("mission", "-1", "--timeout must be positive"),
            ):
                path.write_text(content, encoding="utf-8")
                argv = [str(SCRIPT), "grok", str(path), "--timeout", timeout]
                with self.subTest(content=content, timeout=timeout), patch.object(
                    sys, "argv", argv,
                ), redirect_stderr(io.StringIO()) as stderr, patch.dict(
                    main.__globals__, delegate=lambda *_: self.fail("invalid mission was delegated"),
                ):
                    with self.assertRaises(SystemExit) as exc:
                        main()
                    self.assertEqual(exc.exception.code, 2)
                    self.assertIn(message, stderr.getvalue())

            # Invalid fallback provider is rejected with exit code 2.
            path.write_text("valid mission", encoding="utf-8")
            argv = [str(SCRIPT), "grok", str(path), "--fallback", "unknown:m1:high"]
            with patch.object(sys, "argv", argv), redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as exc:
                    main()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn("unknown fallback provider", stderr.getvalue())

    def test_main_list_models_mode(self):
        expected = {"provider": "agy", "status": "ok", "models": ["gemini-4-neon-high"]}
        mocked = Mock(return_value=expected)
        with patch.object(sys, "argv", [str(SCRIPT), "agy", "--list-models"]), redirect_stdout(
            io.StringIO(),
        ) as stdout, patch.dict(main.__globals__, list_models=mocked):
            self.assertEqual(main(), 0)
            self.assertEqual(json.loads(stdout.getvalue()), expected)
            mocked.assert_called_once_with("agy", 600)

    def test_main_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mission.txt"
            path.write_text("Entrée", encoding="utf-8-sig")
            argv = [str(SCRIPT), "grok", str(path)]
            expected = {"provider": "grok", "status": "ok", "response": "réponse"}
            run = Mock(return_value=expected)
            with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as stdout, patch.dict(
                main.__globals__, delegate=run,
            ):
                self.assertEqual(main(), 0)
                self.assertEqual(json.loads(stdout.getvalue()), expected)
            run.assert_called_once_with("grok", "Entrée", None, None, 600)

    def test_classify_failure_is_generic(self):
        self.assertEqual(classify_failure("failed", "Error 429: rate limit exceeded", exit_code=1), ("quota_exhausted", "provider"))
        self.assertEqual(classify_failure("failed", "Free tier does not support this feature; upgrade required", exit_code=1), ("plan_restricted", "provider"))
        self.assertEqual(classify_failure("failed", "Not authenticated, please log in", exit_code=1), ("auth_required", "provider"))
        self.assertEqual(
            classify_failure("failed", "Model claude-fable-5-2 unavailable on plan", model="claude-fable-5-2", exit_code=1),
            ("model_restricted", "model"),
        )
        # Model-scoped quota must only quarantine provider:model, not the whole provider.
        self.assertEqual(
            classify_failure("failed", "Quota exceeded for model gemini-4-carbon", model="gemini-4-carbon", exit_code=1),
            ("model_quota_exhausted", "model"),
        )
        # Global/account quota mentioning the attempted model name or access must stay provider-scoped.
        self.assertEqual(
            classify_failure("failed", "Account quota exceeded while calling model gemini-4-carbon", model="gemini-4-carbon", exit_code=1),
            ("quota_exhausted", "provider"),
        )
        self.assertEqual(
            classify_failure("failed", "Organization quota reached; model access suspended", model="gemini-4-carbon", exit_code=1),
            ("quota_exhausted", "provider"),
        )
        # CLI option / usage errors mentioning --model or plan mode must never quarantine.
        self.assertEqual(
            classify_failure("failed", "Unknown option --model; check plan mode", model="m1", exit_code=2),
            (None, None),
        )
        # Real 429 quota error that happens to suggest --model must still quarantine the provider.
        self.assertEqual(
            classify_failure("failed", "HTTP 429: account quota exceeded; retry with --model beta", model="alpha", exit_code=1),
            ("quota_exhausted", "provider"),
        )
        # Local OS errors (missing exit_code or Windows Access is denied) must never quarantine.
        self.assertEqual(classify_failure("failed", "[WinError 5] Access is denied", exit_code=None), (None, None))
        self.assertEqual(classify_failure("failed", "[WinError 5] Access is denied", exit_code=1), (None, None))
        self.assertEqual(classify_failure("timeout", "CLI exceeded 30 seconds.", exit_code=None), (None, None))
        self.assertEqual(classify_failure("failed", "Unexpected syntax error in user prompt", exit_code=1), (None, None))

    def test_policy_filters_primary_explicit_fallbacks_and_auto_fallback(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd[0])
            return subprocess.CompletedProcess(cmd, 0, f"{cmd[0]} ok", "")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_run,
        ):
            # Excluded provider in --fallback must never be called.
            res = delegate(
                "grok",
                "mission",
                None,
                None,
                10,
                fallbacks=["codex", "agy"],
                exclude_providers=["grok", "codex"],
            )
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["provider"], "agy")
            self.assertEqual(calls, ["agy"])
            self.assertEqual([a["status"] for a in res["attempts"]], ["excluded", "excluded"])

            # allowed_providers restricts both explicit targets and --auto-fallback.
            calls.clear()
            res2 = delegate(
                "grok",
                "mission",
                None,
                None,
                10,
                fallbacks=["codex"],
                auto_fallback=True,
                allowed_providers=["claude"],
            )
            self.assertEqual(res2["status"], "ok")
            self.assertEqual(res2["provider"], "claude")
            self.assertEqual(calls, ["claude"])

    def test_malformed_health_cache_and_concurrent_updates_are_safe(self):
        # String, bool, non-finite (1e309 -> inf), and huge integer cooldown_until must not crash.
        self._health_file.write_text(
            '{"schema": 1, "entries": {'
            '"grok": {"provider": "grok", "reason": "quota_exhausted", "cooldown_until": "2026-12-01"}, '
            '"agy": {"provider": "agy", "reason": "quota_exhausted", "cooldown_until": true}, '
            '"claude": {"provider": "claude", "reason": "quota_exhausted", "cooldown_until": 1e309}, '
            f'"codex": {{"provider": "codex", "reason": "quota_exhausted", "cooldown_until": {10**400}}}'
            '}}',
            encoding="utf-8",
        )
        status = get_health_status()
        self.assertEqual(status["active_cooldowns"], {})

        # Unwritable health cache makes reset_health report failure and non-zero CLI exit code.
        with patch.dict(reset_health.__globals__, _mutate_health=lambda *a, **kw: (False, "Permission denied")):
            failed_reset = reset_health("grok")
            self.assertEqual(failed_reset["status"], "failed")
            with patch.object(sys, "argv", [str(SCRIPT), "--reset-health"]), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(), 1)
                self.assertEqual(json.loads(out.getvalue())["status"], "failed")

        # Concurrent writes from two threads must preserve both provider cooldowns.
        import threading

        def fail_provider(prov):
            with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess([prov], 1, "", "429 rate limit exceeded"),
            ):
                delegate(prov, "mission", None, None, 5)

        t1 = threading.Thread(target=fail_provider, args=("grok",))
        t2 = threading.Thread(target=fail_provider, args=("claude",))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        active = get_health_status()["active_cooldowns"]
        self.assertIn("grok", active)
        self.assertIn("claude", active)

    def test_cooldown_skips_quarantined_provider_and_falls_back_automatically(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd[0])
            if cmd[0] == "grok":
                return subprocess.CompletedProcess(cmd, 1, "", "Free plan limit reached; upgrade subscription")
            if cmd[0] == "agy":
                return subprocess.CompletedProcess(cmd, 0, "Antigravity handled it", "")
            raise AssertionError(f"Unexpected provider call: {cmd}")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_run,
        ):
            # First call: grok fails (plan/quota) -> recorded in cooldown -> falls back to agy.
            first = delegate("grok", "audit repo", None, None, 10, fallbacks=["agy"])
            self.assertEqual(first["status"], "ok")
            self.assertEqual(first["provider"], "agy")
            self.assertTrue(first["fallback_used"])
            self.assertEqual(calls, ["grok", "agy"])
            self.assertIn("failure_class", first["attempts"][0])

            # Second call: grok is skipped immediately (zero subprocess call) -> agy runs directly.
            calls.clear()
            second = delegate("grok", "audit repo again", None, None, 10, fallbacks=["agy"])
            self.assertEqual(second["status"], "ok")
            self.assertEqual(second["provider"], "agy")
            self.assertEqual(calls, ["agy"])
            self.assertEqual(second["attempts"][0]["status"], "skipped_cooldown")

            # Health inspection reports grok in active cooldown; reset clears it.
            status = get_health_status()
            self.assertIn("grok", status["active_cooldowns"])
            reset_health("grok")
            self.assertNotIn("grok", get_health_status()["active_cooldowns"])

    def test_auto_fallback_requires_allowed_providers_and_excludes_host(self):
        # Programmatic call without allowed_providers is rejected.
        with self.assertRaises(ValueError):
            delegate("grok", "mission", None, None, 10, auto_fallback=True)

        # CLI call with --auto-fallback and no --allow-provider exits with code 2.
        with tempfile.TemporaryDirectory() as directory:
            mission_path = Path(directory) / "m.txt"
            mission_path.write_text("mission", encoding="utf-8")
            with patch.object(sys, "argv", [str(SCRIPT), "grok", str(mission_path), "--auto-fallback"]), redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as exc:
                    main()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn("--allow-provider", err.getvalue())

        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd[0])
            if cmd[0] == "grok":
                return subprocess.CompletedProcess(cmd, 1, "", "429 Too Many Requests: quota exhausted")
            if cmd[0] == "claude":
                return subprocess.CompletedProcess(cmd, 0, "Claude fallback ok", "")
            raise AssertionError(f"Unexpected provider: {cmd}")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_run,
        ):
            result = delegate(
                "grok",
                "mission",
                None,
                None,
                10,
                auto_fallback=True,
                allowed_providers=["grok", "claude", "codex"],
                exclude_providers=["codex"],
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["provider"], "claude")
            self.assertTrue(result["fallback_used"])
            self.assertEqual(calls, ["grok", "claude"])

    def test_write_mode_stops_fallback_after_uncertain_failure_but_allows_prelaunch_skip(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd[0])
            return subprocess.CompletedProcess(cmd, 1, "", "Mid-edit failure after writing partial files")

        # After a launched CLI fails in write mode, fallback must NOT run a second writer.
        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_run,
        ):
            res = delegate("grok", "edit files", None, None, 10, mode="write", fallbacks=["agy"])
            self.assertEqual(res["status"], "failed")
            self.assertTrue(res.get("workspace_uncertain"))
            self.assertFalse(res["fallback_used"])
            self.assertEqual(calls, ["grok"])

        # Pre-launch unavailability (missing binary) has zero workspace side effects -> fallback is safe.
        calls.clear()

        def fake_exec(p):
            return None if p == "grok" else [p]

        with patch.dict(delegate.__globals__, executable_command=fake_exec), patch(
            "subprocess.run", return_value=subprocess.CompletedProcess(["agy"], 0, "agy wrote cleanly", ""),
        ):
            res2 = delegate("grok", "edit files", None, None, 10, mode="write", fallbacks=["agy"])
            self.assertEqual(res2["status"], "ok")
            self.assertEqual(res2["provider"], "agy")
            self.assertTrue(res2["fallback_used"])

        # Pre-launch check failure ('agy models' failed) did NOT start the writer -> fallback is safe, no workspace_uncertain.
        def fake_check_fail(cmd, **kwargs):
            if cmd == ["agy", "models"]:
                return subprocess.CompletedProcess(cmd, 1, "", "agy models unavailable")
            if cmd[0] == "claude":
                return subprocess.CompletedProcess(cmd, 0, "claude wrote cleanly", "")
            raise AssertionError(f"Unexpected cmd: {cmd}")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_check_fail,
        ):
            res3 = delegate(
                "agy", "edit files", "gemini-4-neon", "high", 10,
                mode="write", fallbacks=["claude"], check_models=True,
            )
            self.assertEqual(res3["status"], "ok")
            self.assertEqual(res3["provider"], "claude")
            self.assertTrue(res3["fallback_used"])

        # Timeout after mission started in write mode must set workspace_uncertain=True.
        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=subprocess.TimeoutExpired("grok", 10),
        ):
            res4 = delegate("grok", "edit files", None, None, 10, mode="write", fallbacks=["agy"])
            self.assertEqual(res4["status"], "timeout")
            self.assertTrue(res4.get("workspace_uncertain"))
            self.assertFalse(res4["fallback_used"])

        # OSError reading Codex last-message.txt AFTER codex ran (rc=0) must NOT trigger a second writer.
        post_calls = []

        def fake_codex_runs_then_unreadable(cmd, **kwargs):
            post_calls.append(cmd[0])
            if cmd[0] == "codex":
                # Create a directory at last-message.txt so Path.read_text raises OSError (IsADirectoryError/PermissionError).
                Path(cmd[cmd.index("-o") + 1]).mkdir()
                return subprocess.CompletedProcess(cmd, 0, "", "")
            raise AssertionError(f"Second writer should never run: {cmd}")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_codex_runs_then_unreadable,
        ):
            res5 = delegate("codex", "edit files", None, None, 10, mode="write", fallbacks=["claude"])
            self.assertEqual(res5["status"], "failed")
            self.assertTrue(res5.get("workspace_uncertain"))
            self.assertFalse(res5["fallback_used"])
            self.assertEqual(post_calls, ["codex"])

        # Communication OSError (e.g. BrokenPipeError) during subprocess.run in write mode must also stop fallback.
        comm_calls = []

        def fake_comm_error(cmd, **kwargs):
            comm_calls.append(cmd[0])
            raise BrokenPipeError("Pipe closed during communication after process start")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=fake_comm_error,
        ):
            res6 = delegate("codex", "edit files", None, None, 10, mode="write", fallbacks=["claude"])
            self.assertEqual(res6["status"], "failed")
            self.assertTrue(res6.get("workspace_uncertain"))
            self.assertFalse(res6["fallback_used"])
            self.assertEqual(comm_calls, ["codex"])

    def test_failure_does_not_downgrade_longer_concurrent_quarantine(self):
        def run_while_another_process_sets_auth_quarantine(cmd, **kwargs):
            now_ts = int(2_000_000_000)
            longer = {
                "provider": "grok",
                "model": None,
                "reason": "auth_required",
                "error": "401 Unauthorized",
                "recorded_at": now_ts,
                "cooldown_until": now_ts + 43200,
            }
            self._health_file.write_text(json.dumps({"schema": 1, "entries": {"grok": longer}}), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 1, "", "429 rate limit exceeded")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "time.time", return_value=2_000_000_000.0,
        ), patch(
            "subprocess.run", side_effect=run_while_another_process_sets_auth_quarantine,
        ):
            res = delegate("grok", "mission", None, None, 10)
            self.assertEqual(res["status"], "failed")

        active = get_health_status(now=2_000_000_010)["active_cooldowns"]
        self.assertIn("grok", active)
        self.assertEqual(active["grok"]["reason"], "auth_required")
        self.assertEqual(active["grok"]["cooldown_until"], 2_000_043_200)

    def test_success_does_not_erase_newer_concurrent_quarantine(self):
        # Seed an old expired cooldown for grok so the invocation loads it at start.
        old_entry = {
            "provider": "grok",
            "model": None,
            "reason": "quota_exhausted",
            "error": "old quota",
            "recorded_at": 100,
            "cooldown_until": 200,
        }
        self._health_file.write_text(json.dumps({"schema": 1, "entries": {"grok": old_entry}}), encoding="utf-8")

        def run_while_another_process_quarantines(cmd, **kwargs):
            # Another process records a fresh auth_required quarantine on disk mid-flight.
            newer = {
                "provider": "grok",
                "model": None,
                "reason": "auth_required",
                "error": "401 Unauthorized",
                "recorded_at": int(2_000_000_000),
                "cooldown_until": int(2_000_043_200),
            }
            self._health_file.write_text(json.dumps({"schema": 1, "entries": {"grok": newer}}), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        with patch.dict(delegate.__globals__, executable_command=lambda p: [p]), patch(
            "subprocess.run", side_effect=run_while_another_process_quarantines,
        ):
            res = delegate("grok", "mission", None, None, 10)
            self.assertEqual(res["status"], "ok")

        # The newer auth_required quarantine must still be present on disk.
        active = get_health_status(now=2_000_000_010)["active_cooldowns"]
        self.assertIn("grok", active)
        self.assertEqual(active["grok"]["reason"], "auth_required")

    def test_external_delegation_skills_document_generous_timeouts(self):
        root = SCRIPT.parents[3]
        for rel in (
            "skills/external-delegation/SKILL.md",
            "plugins/quota-orchestrator/codex-skills/external-delegation/SKILL.md",
            "plugins/quota-orchestrator/claude/.claude/skills/external-delegation/SKILL.md",
        ):
            text = (root / rel).read_text(encoding="utf-8")
            with self.subTest(skill=rel):
                self.assertIn("--timeout <SECONDS>` (default `600`)", text)
                self.assertIn("generous timeout", text)
                self.assertIn("900", text)


if __name__ == "__main__":
    unittest.main()
