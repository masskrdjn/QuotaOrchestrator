"""Build a deterministic Vibe plugin archive for GitHub Releases."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PACKAGE = "quota-orchestrator"
FILES = (
    ("plugin.json", ROOT / "vibe/plugin.json"),
    ("skills/route/SKILL.md", ROOT / "vibe/skills/route/SKILL.md"),
    ("scripts/delegate_external.py", ROOT / "plugins/quota-orchestrator/scripts/delegate_external.py"),
)
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)


def archive_bytes():
    manifest = json.loads(FILES[0][1].read_text(encoding="utf-8"))
    version = manifest["version"]
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative, source in FILES:
            info = zipfile.ZipInfo(f"{PACKAGE}/{relative}", FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if relative.startswith("scripts/") else 0o644
            info.external_attr = (0o100000 | mode) << 16
            content = source.read_bytes().replace(b"\r\n", b"\n")
            archive.writestr(info, content)
    return version, memory.getvalue()


def build():
    version, content = archive_bytes()
    output = DIST / f"{PACKAGE}-vibe-{version}.zip"
    output.parent.mkdir(exist_ok=True)
    if output.exists() and output.read_bytes() != content:
        output.unlink()
    output.write_bytes(content)
    return output, hashlib.sha256(content).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check that the archive is up to date.")
    args = parser.parse_args()
    version, expected = archive_bytes()
    output = DIST / f"{PACKAGE}-vibe-{version}.zip"
    if args.check:
        if not output.is_file() or output.read_bytes() != expected:
            print(f"Vibe bundle check failed: {output}", file=sys.stderr)
            return 1
        print(f"OK: Vibe bundle {output.name} ({hashlib.sha256(expected).hexdigest()})")
    else:
        output, digest = build()
        print(f"Built {output.relative_to(ROOT)} ({output.stat().st_size} bytes)")
        print(f"SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
