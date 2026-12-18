"""Check the standalone Vibe package without touching an installed profile."""

import json
from io import BytesIO
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
install = runpy.run_path(str(ROOT / "scripts/install_vibe.py"))["install"]
install_archive = runpy.run_path(str(ROOT / "scripts/install_vibe.py"))["install_archive"]
installer = runpy.run_path(str(ROOT / "scripts/install_vibe.py"))


class VibePlugin(unittest.TestCase):
    def test_self_contained_installation(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "plugins"
            plugin = install(directory)
            self.assertTrue((plugin / "scripts/delegate_external.py").is_file())
            manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
            codex = json.loads((ROOT / "plugins/quota-orchestrator/.codex-plugin/plugin.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], codex["name"])
            self.assertEqual(manifest["version"], codex["version"])
            self.assertEqual(manifest["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
            skill = plugin / "skills/route/SKILL.md"
            body = skill.read_text(encoding="utf-8")
            self.assertIn("name: route", body)
            self.assertIn("--candidates vibe", body)
            relative = "../../scripts/delegate_external.py"
            self.assertIn(relative, body)
            helper = (skill.parent / relative).resolve()
            self.assertEqual(helper.read_bytes(),
                             (ROOT / "plugins/quota-orchestrator/scripts/delegate_external.py").read_bytes())
            result = subprocess.run(
                [sys.executable, str(helper), "--candidates", "vibe"], cwd=tmp,
                env={**os.environ, "PATH": "", "QUOTA_ORCHESTRATOR_HEALTH_FILE": str(Path(tmp) / "health")},
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(json.loads(result.stdout), {"host": "vibe", "candidates": []})
            self.assertEqual(install(directory), plugin)
            skill.write_text("custom", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                install(directory)
            self.assertEqual(skill.read_text(encoding="utf-8"), "custom")

    def test_release_archive_install_and_version_validation(self):
        runpy.run_path(str(ROOT / "scripts/build_vibe_bundle.py"))["build"]()
        version = json.loads((ROOT / "vibe/plugin.json").read_text(encoding="utf-8"))["version"]
        bundle = ROOT / f"dist/quota-orchestrator-vibe-{version}.zip"
        with tempfile.TemporaryDirectory() as tmp:
            installed = install_archive(Path(tmp), bundle.read_bytes(), version)
            self.assertTrue((installed / "scripts/delegate_external.py").is_file())
            self.assertEqual(install_archive(Path(tmp), bundle.read_bytes(), version), installed)
            with self.assertRaises(ValueError):
                install_archive(Path(tmp), bundle.read_bytes(), "0.18.0")

    def test_release_download_uses_a_versioned_github_asset(self):
        requests = []

        def fake_urlopen(url, timeout):
            requests.append((url, timeout))
            return BytesIO(b"release archive")

        with patch.dict(installer["download_release"].__globals__, {"urlopen": fake_urlopen}):
            self.assertEqual(installer["download_release"]("0.19.0"), b"release archive")
        self.assertEqual(requests, [(
            "https://github.com/masskrdjn/QuotaOrchestrator/releases/download/"
            "v0.19.0/quota-orchestrator-vibe-0.19.0.zip",
            60,
        )])
