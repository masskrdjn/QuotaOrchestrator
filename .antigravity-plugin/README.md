# QuotaOrchestrator for Antigravity (Google Gemini)

[Français](README.fr.md) · [Repository overview](../README.md) · [Codex guide](../plugins/quota-orchestrator/codex/README.md) · [Claude Code guide](../plugins/quota-orchestrator/claude/README.md)

Selective multi-model routing for **Google Gemini** models in **Google Antigravity** (App, CLI, and IDE). Delegates substantial, well-scoped work to specialized subagents and lower-cost Gemini tiers while keeping decisions, integration, and small local tasks at the primary agent.

> [!IMPORTANT]
> Current plugin version: **0.22.0**.

## Prerequisites

- **Google Antigravity** (`agy` CLI, App, or IDE).
- **Python 3.11+** available on `PATH` as `python` (required by the `PreToolUse` delegation guard hook).

## Installation

### From GitHub

```bash
agy plugin install https://github.com/masskrdjn/QuotaOrchestrator
```

### From a local checkout

```bash
agy plugin validate .
agy plugin install .
agy plugin list
```

> **Note (multi-tool repository)**: `agy plugin validate .` reports one expected warning on the repository's root `AGENTS.md` (used by Codex and contributors; Antigravity loads `rules/AGENTS.md` instead). The standalone `.zip` release bundle passes `agy plugin validate --strict` with zero warnings.

### Packaging and Marketplace release

Antigravity's `marketplace.json` validator (`agy plugin validate ./.antigravity-plugin/marketplace.json`) requires an `https://` archive URL and its matching `sha256` checksum. From the repository root, build and verify the deterministic `.zip` bundle before publishing a GitHub release:

```bash
python scripts/build_antigravity_bundle.py
python scripts/build_antigravity_bundle.py --check
agy plugin validate --strict ./dist/quota-orchestrator-antigravity-0.22.0.zip
```

Attach the generated `dist/quota-orchestrator-antigravity-<version>.zip` to the matching GitHub Release (`v<version>`), then verify the remote catalog with `agy plugin validate --strict ./.antigravity-plugin/marketplace.json`.

## Included components

- **7 custom subagents** (`agents/*.md`) for `invoke_subagent`:
  - `runner` (`flash_lite`) — long validation suites and independent test matrices.
  - `scout` (`flash`) — read-only codebase exploration with `path:line` evidence.
  - `researcher` (`flash`) — multi-source web and documentation research.
  - `builder-flash` (`flash`) — well-specified, reliably testable implementation.
  - `builder` (`pro`) — complex implementation requiring technical judgment.
  - `strategist` (`pro`) — read-only framing, decomposition, and specification.
  - `architect` (`pro`) — rare, high-stakes architectural decisions on a bounded brief.
- **Always-on routing rules** (`rules/AGENTS.md`) — triage thresholds, same-model/effort ban, and quota preservation.
- **On-demand routing skill** (`skills/quota-orchestrator/SKILL.md`) — full Google Gemini model & effort routing matrix for `swarm` and `agy --model` (`gemini-helium-*`, `gemini-4-hydrogen-*`, `gemini-4-neon-*`, `gemini-4-carbon-*`).
- **PreToolUse delegation guard** (`hooks.json` + `scripts/check_delegation.py`) — blocks redundant delegations that would run a child on the exact same model and effort as the parent (`invoke_subagent` with `Model="inherit"` on generic roles, or `swarm` `add` with missing/identical `model`). Requires Python 3.11+ available as `python`.
- **PreToolUse temp-dir preflight** (`hooks.json` + `scripts/env_preflight.py`) — before test commands, runs a stateless `mkdtemp → write → read → list → unlink → rmdir` check on the active temporary directory and stops immediately with a one-line diagnostic instead of letting dozens of tests fail with permission errors; disable with `QUOTA_ORCHESTRATOR_DISABLE_ENV_PREFLIGHT=1`.
- **External delegation skill** (`skills/external-delegation/SKILL.md` + `scripts/delegate_external.py`) — orchestrates cross-CLI missions across installed Codex, Claude Code, Grok Build, Mistral Vibe, and Antigravity CLIs with capability and effort matching, bounded `read`/`write` modes, model availability checks (`--check-models` / `--list-models`), and ordered `--fallback` chains.
- **SessionStart update checker** (`hooks.json` + `scripts/check_updates.py`) — checks GitHub at most once every **2 hours** (cached locally, 2-second timeout, fails open offline) and displays a non-blocking `systemMessage` when a newer version of QuotaOrchestrator is available. Never modifies plugin files automatically; disable with `QUOTA_ORCHESTRATOR_DISABLE_UPDATE_CHECK=1`.

## Google Gemini model tiers

| Surface | Tier / Model IDs | Typical Role |
|---|---|---|
| `invoke_subagent` | `flash_lite` | `runner` |
| `invoke_subagent` | `flash` | `scout`, `researcher`, `builder-flash` |
| `invoke_subagent` | `pro` | `builder`, `strategist`, `architect` |
| `swarm` / CLI | `gemini-helium-{low,medium,high,xhigh}` | Validation (low), exploration and research (medium), scoped fixes (high), demanding but bounded work (xhigh) |
| `swarm` / CLI | `gemini-4-hydrogen-{low,medium,high,xhigh}` | Fallback when Helium is unavailable and the task remains verifiable |
| `swarm` / CLI | `gemini-4-neon-{low,medium,high,xhigh}` | Default root, complex engineering, multi-file integration ($3.00 / $15.00 per 1M tokens) |
| `swarm` / CLI | `gemini-4-carbon-{low,medium,high}` | Rare frontier reasoning & `architect` consultations ($4.00 / $20.00 per 1M tokens; separate weekly quota pool) |

On December 18, 2026, [Google](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) announced a 1M-token context for Helium and API prices of $1.50 per million input tokens and $7.50 per million output tokens. Gains over Hydrogen remain unmeasured here. Check your quota separately and confirm IDs with `agy models` or `swarm(action="models", all=true)`. The observed CLI catalog includes neither the API’s `minimal` effort nor Gemini 3.8 Flash. Native tiers remain abstract.

## Routing policy & safety boundaries

- **Small local work stays at the root**: single-file edits, direct checks, single-source lookups, and tasks with a known entry point do not amortize subagent coordination.
- **No redundant delegation**: delegating to the same model and effort as the parent is forbidden and blocked by `scripts/check_delegation.py`.
- **No polling**: after calling `invoke_subagent`, do not poll — wait for the automatic wakeup notification.
- **Isolated parallel edits**: never let two implementation workers edit the same files concurrently; use disjoint scopes or `workspace: "share"` / `"branch"` in `swarm`.
- **Read-only boundaries**: `architect` and `strategist` never edit files or delegate; delegated subagents never load the routing skill or spawn further agents.
- **Never bypass permissions**: do not run Antigravity with `--dangerously-skip-permissions` to defeat role restrictions.

## Validation

From the repository root:

```bash
python -m unittest tests/antigravity_plugin_test.py
agy plugin validate .
python scripts/build_antigravity_bundle.py --check
```
