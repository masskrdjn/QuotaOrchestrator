#!/usr/bin/env python3
"""Stateless PreToolUse temporary-directory preflight for QuotaOrchestrator.

Before running a test suite command, verifies that Python's active temporary
directory supports the full lifecycle used by test runners and
`tempfile.TemporaryDirectory`:
  mkdtemp -> write -> read -> list -> unlink -> rmdir

Never writes inside the workspace, never modifies TEMP/TMP/TMPDIR, never
bypasses the host sandbox, and leaves no state file on disk.

Hooks supported:
- Antigravity (`toolCall.name == "run_command"`, `args.CommandLine`)
- Codex / Claude Code (`exec_command`, `shell_command`, `shell`, `Bash`)

CLI usage:
  python scripts/env_preflight.py --check
  python scripts/env_preflight.py --check --json
  python scripts/env_preflight.py --temp-dir /path/to/tmp --cwd /path/to/repo
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

MAX_INPUT = 1024 * 1024
DISABLE_ENV_VAR = "QUOTA_ORCHESTRATOR_DISABLE_ENV_PREFLIGHT"
TEMP_ENV_VARS = ("TEMP", "TMP", "TMPDIR")
STANDARD_SHELL_TOOLS = re.compile(
    r"(?:^|[.:])(?:exec_command|shell_command|shell)$|^Bash$",
    re.IGNORECASE,
)

ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*$")
TEST_FILE_RE = re.compile(r"^(?:test_.*\.py|.*_test\.py)$", re.IGNORECASE)
PYTHON_EXE_RE = re.compile(r"^(?:python(?:3(?:\.\d+)?)?|py)$")
PYTHON_VERSION_FLAG_RE = re.compile(r"^-3(?:\.\d+)?$")
PYTHON_NO_VALUE_FLAGS = {"-B", "-u", "-s", "-S", "-E", "-I", "-O", "-OO", "-v", "-q"}
PYTHON_VALUE_FLAGS = {"-W", "-X"}

SIMPLE_WRAPPERS = {"env", "time", "nice", "exec", "npx", "pnpx", "bunx"}
RUN_WRAPPERS = {"uv", "poetry", "pipenv", "pdm", "hatch"}
DIRECT_TEST_RUNNERS = {
    "pytest",
    "py.test",
    "vitest",
    "jest",
    "mocha",
    "ava",
    "tap",
    "rspec",
    "phpunit",
    "ctest",
    "nosetests",
    "tox",
    "nox",
}
JS_PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
SUBCOMMAND_TEST_TOOLS = {"go", "dotnet", "playwright", "mix"}
ARG_TEST_TOOLS = {"mvn", "mvnw", "gradle", "gradlew"}


def _format_error(exc: OSError) -> str:
    parts = [type(exc).__name__]
    winerror = getattr(exc, "winerror", None)
    if winerror is not None:
        parts.append(f"WinError {winerror}")
    elif exc.errno is not None:
        parts.append(f"errno {exc.errno}")
    detail = exc.strerror or str(exc)
    if detail:
        parts.append(detail)
    return " - ".join(parts)


def _active_temp_env() -> dict[str, str]:
    return {name: os.environ[name] for name in TEMP_ENV_VARS if name in os.environ}


def _compute_outside_cwd(root: Path, cwd: str | Path | None) -> bool | None:
    if cwd is None or (isinstance(cwd, str) and not cwd.strip()):
        return None
    try:
        cwd_path = Path(cwd)
        if not cwd_path.is_dir():
            return None
        return not root.resolve().is_relative_to(cwd_path.resolve())
    except OSError:
        return None


def probe_temp_dir(
    temp_root: str | Path | None = None,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Check mkdtemp -> write -> read -> list -> unlink -> rmdir in temp_root."""
    env_vars = _active_temp_env()
    try:
        root = Path(temp_root) if temp_root is not None else Path(tempfile.gettempdir())
    except OSError as exc:
        return {
            "ok": False,
            "temp_dir": str(temp_root) if temp_root is not None else "",
            "step": "mkdtemp",
            "error": _format_error(exc),
            "env": env_vars,
            "outside_cwd": None,
        }

    outside_cwd = _compute_outside_cwd(root, cwd)
    step = "mkdtemp"
    created: Path | None = None
    probe_file: Path | None = None

    try:
        created = Path(tempfile.mkdtemp(prefix="qo-preflight-", dir=str(root)))
        probe_file = created / "probe.txt"

        step = "write"
        probe_file.write_text("ok", encoding="utf-8")

        step = "read"
        if probe_file.read_text(encoding="utf-8") != "ok":
            raise OSError("unexpected probe content")

        step = "list"
        names = [entry.name for entry in created.iterdir()]
        if "probe.txt" not in names:
            raise OSError("probe file missing from directory listing")

        step = "unlink"
        probe_file.unlink()

        step = "rmdir"
        created.rmdir()
    except OSError as exc:
        if step != "rmdir" and created is not None:
            try:
                if probe_file is not None:
                    probe_file.unlink(missing_ok=True)
            except OSError:
                pass
            try:
                created.rmdir()
            except OSError:
                pass
        return {
            "ok": False,
            "temp_dir": str(root),
            "step": step,
            "error": _format_error(exc),
            "env": env_vars,
            "outside_cwd": outside_cwd,
        }

    return {
        "ok": True,
        "temp_dir": str(root),
        "step": None,
        "error": None,
        "env": env_vars,
        "outside_cwd": outside_cwd,
    }


def format_failure(report: dict[str, Any]) -> str:
    """Format a concise, single-line French diagnostic for a failed probe."""
    step = report.get("step") or "inconnu"
    temp_dir = report.get("temp_dir") or "inconnu"
    error = report.get("error") or "erreur inconnue"
    env_vars = report.get("env") or {}
    if env_vars:
        env_text = ", ".join(f"{name}={value}" for name, value in env_vars.items())
    else:
        env_text = "non définies"
    location_hint = " (hors du workspace courant)" if report.get("outside_cwd") is True else ""
    return (
        f"QuotaOrchestrator preflight échoué à l'étape '{step}' dans '{temp_dir}'{location_hint} "
        f"[{env_text}] : {error}. "
        "Arrêt immédiat : corrigez l'environnement ou les autorisations de l'hôte "
        "sans éditer les tests ni contourner le bac à sable."
    )


def split_segments(command: str) -> list[str]:
    """Split shell command segments on ;, &&, ||, |, newline while preserving backslashes."""
    segments: list[str] = []
    current: list[str] = []
    quote: str | None = None
    index = 0
    length = len(command)

    while index < length:
        char = command[index]
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
            index += 1
            continue

        if char in {"'", '"'}:
            quote = char
            current.append(char)
            index += 1
            continue

        if char in {";", "\n", "\r"}:
            segment = "".join(current).strip()
            if segment:
                segments.append(segment)
            current = []
            index += 1
            continue

        if char in {"&", "|"}:
            if index + 1 < length and command[index + 1] == char:
                segment = "".join(current).strip()
                if segment:
                    segments.append(segment)
                current = []
                index += 2
                continue
            if char == "|":
                segment = "".join(current).strip()
                if segment:
                    segments.append(segment)
                current = []
                index += 1
                continue
            # Single '&' (e.g. PowerShell call operator `& "python.exe"`) stays in segment.
            current.append(char)
            index += 1
            continue

        current.append(char)
        index += 1

    trailing = "".join(current).strip()
    if trailing:
        segments.append(trailing)
    return segments


def tokenize(segment: str) -> list[str]:
    """Tokenize a segment respecting quotes while preserving Windows backslashes."""
    tokens: list[str] = []
    current: list[str] = []
    quote: str | None = None
    in_token = False

    for char in segment:
        if quote is not None:
            if char == quote:
                quote = None
            else:
                current.append(char)
            continue

        if char in {"'", '"'}:
            quote = char
            in_token = True
            continue

        if char.isspace():
            if in_token:
                tokens.append("".join(current))
                current = []
                in_token = False
            continue

        current.append(char)
        in_token = True

    if in_token:
        tokens.append("".join(current))
    return tokens


def _normalize_exe(token: str) -> str:
    # Handle both POSIX and Windows separators regardless of host OS.
    basename = token.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    for suffix in (".exe", ".cmd", ".bat", ".ps1"):
        if basename.endswith(suffix):
            return basename[: -len(suffix)]
    return basename


def _strip_wrappers(tokens: list[str]) -> list[str]:
    index = 0
    total = len(tokens)
    while index < total:
        token = tokens[index]
        if token == "&":
            index += 1
            continue
        if token.startswith("&") and len(token) > 1:
            tokens = [token[1:], *tokens[index + 1 :]]
            index = 0
            total = len(tokens)
            continue
        if ENV_ASSIGN_RE.match(token):
            index += 1
            continue

        exe = _normalize_exe(token)
        if exe in SIMPLE_WRAPPERS:
            index += 1
            continue
        if exe == "timeout" and index + 1 < total:
            index += 2
            continue
        if exe in RUN_WRAPPERS and index + 1 < total and tokens[index + 1].lower() == "run":
            index += 2
            continue
        break
    return tokens[index:]


def _is_python_test_invocation(args: list[str]) -> bool:
    index = 0
    total = len(args)
    while index < total:
        arg = args[index]
        if arg == "-c" or arg.startswith("-c"):
            return False
        if arg == "-m":
            if index + 1 >= total:
                return False
            module = args[index + 1].lower()
            return (
                module == "unittest"
                or module.startswith("unittest.")
                or module == "pytest"
                or module.startswith("pytest.")
            )
        if arg.startswith("-m") and len(arg) > 2:
            module = arg[2:].lower()
            return (
                module == "unittest"
                or module.startswith("unittest.")
                or module == "pytest"
                or module.startswith("pytest.")
            )
        if arg in PYTHON_VALUE_FLAGS:
            index += 2
            continue
        if len(arg) > 2 and arg[:2] in PYTHON_VALUE_FLAGS:
            index += 1
            continue
        if arg in PYTHON_NO_VALUE_FLAGS or PYTHON_VERSION_FLAG_RE.fullmatch(arg):
            index += 1
            continue
        if arg == "--":
            index += 1
            break
        if arg.startswith("-"):
            index += 1
            continue
        break

    if index >= total:
        return False
    basename = args[index].rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return bool(TEST_FILE_RE.fullmatch(basename))


def _is_test_segment(segment: str) -> bool:
    tokens = _strip_wrappers(tokenize(segment))
    if not tokens:
        return False
    exe = _normalize_exe(tokens[0])
    args = tokens[1:]

    if exe in DIRECT_TEST_RUNNERS:
        return True

    if PYTHON_EXE_RE.fullmatch(exe):
        return _is_python_test_invocation(args)

    if exe in JS_PACKAGE_MANAGERS:
        if not args:
            return False
        sub = args[0].lower()
        if sub in {"test", "t"}:
            return True
        if sub == "run" and len(args) >= 2:
            script = args[1].lower()
            return script == "test" or script.startswith(("test:", "test-", "test_"))
        return False

    if exe == "cargo":
        return bool(args) and args[0].lower() in {"test", "nextest"}

    if exe in SUBCOMMAND_TEST_TOOLS:
        return bool(args) and args[0].lower() == "test"

    if exe in ARG_TEST_TOOLS:
        return any(arg.lower() == "test" for arg in args)

    return False


def is_test_command(command: str) -> bool:
    """Return True when any segment in command invokes a supported test runner."""
    if not isinstance(command, str) or not command.strip():
        return False
    return any(_is_test_segment(segment) for segment in split_segments(command))


def extract_shell_command(event: dict[str, Any]) -> tuple[str, str | None, str | None]:
    """Return (protocol, command_line, cwd) for Antigravity or Codex/Claude hook events."""
    cwd = event.get("cwd") if isinstance(event.get("cwd"), str) else None
    tool_call = event.get("toolCall")
    if isinstance(tool_call, dict):
        name = str(tool_call.get("name") or "").strip().lower()
        if name != "run_command":
            return "antigravity", None, cwd
        args = tool_call.get("args")
        if not isinstance(args, dict):
            return "antigravity", None, cwd
        cmd = args.get("CommandLine")
        return "antigravity", (cmd if isinstance(cmd, str) else None), cwd

    tool_name = str(event.get("tool_name") or "").strip()
    if not STANDARD_SHELL_TOOLS.search(tool_name):
        return "standard", None, cwd
    tool_input = event.get("tool_input")
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except ValueError:
            return "standard", None, cwd
    if not isinstance(tool_input, dict):
        return "standard", None, cwd
    cmd = tool_input.get("command")
    if not isinstance(cmd, str):
        cmd = tool_input.get("cmd")
    return "standard", (cmd if isinstance(cmd, str) else None), cwd


def evaluate(
    event: dict[str, Any],
    *,
    probe_fn: Callable[..., dict[str, Any]] = probe_temp_dir,
) -> dict[str, Any] | None:
    """Evaluate a PreToolUse event. Returns JSON payload or None for silent allow."""
    protocol, command, cwd = extract_shell_command(event)
    allow_payload = {"decision": "allow"} if protocol == "antigravity" else None

    if os.environ.get(DISABLE_ENV_VAR) == "1":
        return allow_payload
    if not command or not is_test_command(command):
        return allow_payload

    report = probe_fn(cwd=cwd)
    if report.get("ok"):
        return allow_payload

    reason = format_failure(report)
    if protocol == "antigravity":
        return {"decision": "deny", "reason": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _run_cli(args: argparse.Namespace) -> int:
    report = probe_temp_dir(temp_root=args.temp_dir, cwd=args.cwd)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    elif report["ok"]:
        print(f"OK: temp dir writable ({report['temp_dir']})")
    else:
        print(format_failure(report), file=sys.stderr)
    return 0 if report["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run the temp-dir probe directly.")
    parser.add_argument("--temp-dir", help="Explicit temporary directory to probe.")
    parser.add_argument("--cwd", help="Optional workspace path for read-only location reporting.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output in CLI mode.")
    args = parser.parse_args(argv)

    if args.check or args.temp_dir is not None or args.json:
        return _run_cli(args)

    raw = sys.stdin.read(MAX_INPUT)
    if not raw.strip():
        return 0
    try:
        event = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(event, dict):
        return 0

    output = evaluate(event)
    if output is not None:
        print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
