"""Check the standalone Vibe package without touching an installed profile."""

from contextlib import redirect_stderr
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile


ROOT = Path(__file__).resolve().parents[1]
installer = runpy.run_path(str(ROOT / "scripts/install_vibe.py"))
bundler = runpy.run_path(str(ROOT / "scripts/build_vibe_bundle.py"))
install = installer["install"]
install_archive = installer["install_archive"]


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
            expected_helper = (
                ROOT / "plugins/quota-orchestrator/scripts/delegate_external.py"
            ).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(helper.read_bytes(), expected_helper)
            result = subprocess.run(
                [sys.executable, str(helper), "--candidates", "vibe"], cwd=tmp,
                env={**os.environ, "PATH": "", "QUOTA_ORCHESTRATOR_HEALTH_FILE": str(Path(tmp) / "health")},
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(json.loads(result.stdout), {"host": "vibe", "candidates": []})
            self.assertEqual(install(directory), plugin)

            # Extra custom file in an existing install must be preserved and rejected.
            extra = plugin / "custom.txt"
            extra.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                install(directory)
            self.assertEqual(extra.read_text(encoding="utf-8"), "keep")
            extra.unlink()

            skill.write_text("custom", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                install(directory)
            self.assertEqual(skill.read_text(encoding="utf-8"), "custom")

    def test_release_archive_install_and_version_validation(self):
        version, bundle_bytes = bundler["archive_bytes"]()
        with zipfile.ZipFile(BytesIO(bundle_bytes)) as archive:
            for info in archive.infolist():
                data = archive.read(info)
                self.assertNotIn(b"\r\n", data, f"CRLF found in {info.filename}")
                mode = (info.external_attr >> 16) & 0o777
                if info.filename.endswith(".py"):
                    self.assertEqual(mode, 0o755)
                else:
                    self.assertEqual(mode, 0o644)

        with tempfile.TemporaryDirectory() as tmp:
            plugins_dir = Path(tmp) / "plugins"
            installed = install_archive(plugins_dir, bundle_bytes, version)
            self.assertTrue((installed / "scripts/delegate_external.py").is_file())
            # Re-installing from archive or local checkout is idempotent.
            self.assertEqual(install_archive(plugins_dir, bundle_bytes, version), installed)
            self.assertEqual(install(plugins_dir), installed)
            with self.assertRaises(ValueError):
                install_archive(plugins_dir, bundle_bytes, "0.18.0")
            with self.assertRaises(ValueError):
                install_archive(plugins_dir, bundle_bytes, f"v{version}")

        # Duplicate zip entries must be rejected even if the set of names matches.
        duplicate_buf = BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(BytesIO(bundle_bytes)) as src, zipfile.ZipFile(duplicate_buf, "w") as dst:
                for info in src.infolist():
                    dst.writestr(info, src.read(info))
                first = src.infolist()[0]
                dst.writestr(first, src.read(first))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                install_archive(Path(tmp), duplicate_buf.getvalue(), version)

    def test_release_download_uses_a_versioned_github_asset(self):
        requests = []

        def fake_urlopen(url, timeout):
            requests.append((url, timeout))
            return BytesIO(b"release archive")

        with patch.dict(installer["download_release"].__globals__, {"urlopen": fake_urlopen}):
            self.assertEqual(installer["download_release"]("0.19.0"), b"release archive")
            for invalid in ("v0.19.0", "../0.19.0", "0.19", "latest"):
                with self.assertRaises(ValueError):
                    installer["download_release"](invalid)
        self.assertEqual(requests, [(
            "https://github.com/masskrdjn/QuotaOrchestrator/releases/download/"
            "v0.19.0/quota-orchestrator-vibe-0.19.0.zip",
            60,
        )])

    def test_cli_rejects_mutually_exclusive_archive_and_local(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as ctx:
            installer["main"](["--archive", "bundle.zip", "--local"])
        self.assertEqual(ctx.exception.code, 2)
