"""Install QuotaOrchestrator for Vibe from a local checkout or GitHub release."""

import argparse
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "masskrdjn/QuotaOrchestrator"
VERSION = "0.19.0"
PACKAGE = "quota-orchestrator"
FILES = (
    "plugin.json",
    "skills/route/SKILL.md",
    "scripts/delegate_external.py",
)


def install(plugins_dir: Path, source: Path | None = None) -> Path:
    source = source or ROOT / "vibe"
    sources = {
        "plugin.json": source / "plugin.json",
        "skills/route/SKILL.md": source / "skills/route/SKILL.md",
        "scripts/delegate_external.py": (
            ROOT / "plugins/quota-orchestrator/scripts/delegate_external.py"
            if source.resolve() == (ROOT / "vibe").resolve()
            else source / "scripts/delegate_external.py"
        ),
    }
    target = plugins_dir / PACKAGE
    if target.is_symlink() or target.exists():
        if not target.is_symlink() and target.is_dir() and all(
            (target / name).is_file() and (target / name).read_bytes() == file.read_bytes()
            for name, file in sources.items()
        ):
            return target
        raise FileExistsError(f"Existing installation preserved. Review or back up {target} first.")

    plugins_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=plugins_dir) as tmp:
        stage = Path(tmp) / PACKAGE
        for name, file in sources.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, path)
        stage.rename(target)
    return target


def install_archive(plugins_dir: Path, archive_data: bytes, version: str) -> Path:
    with zipfile.ZipFile(io.BytesIO(archive_data)) as archive:
        expected = {f"{PACKAGE}/{name}" for name in FILES}
        if set(archive.namelist()) != expected:
            raise ValueError("The Vibe release archive has an unexpected file list.")
        files = {}
        for name in FILES:
            info = archive.getinfo(f"{PACKAGE}/{name}")
            if info.is_dir() or info.file_size > 2_000_000:
                raise ValueError(f"Invalid file in Vibe release archive: {name}")
            files[name] = archive.read(info)
    manifest = json.loads(files["plugin.json"])
    if manifest.get("name") != PACKAGE or manifest.get("version") != version:
        raise ValueError("The downloaded Vibe plugin name or version does not match the request.")

    target = plugins_dir / PACKAGE
    if target.is_symlink() or target.exists():
        if not target.is_symlink() and target.is_dir() and all(
            (target / name).is_file() and (target / name).read_bytes() == content
            for name, content in files.items()
        ):
            return target
        raise FileExistsError(f"Existing installation preserved. Review or back up {target} first.")

    plugins_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=plugins_dir) as tmp:
        stage = Path(tmp) / PACKAGE
        for name, content in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        stage.rename(target)
    return target


def download_release(version: str) -> bytes:
    url = (
        f"https://github.com/{REPOSITORY}/releases/download/v{version}/"
        f"{PACKAGE}-vibe-{version}.zip"
    )
    with urlopen(url, timeout=60) as response:
        data = response.read(20_000_001)
    if len(data) > 20_000_000:
        raise ValueError("The Vibe release archive is unexpectedly large.")
    return data


def default_plugins_dir() -> Path:
    vibe_home = os.environ.get("VIBE_HOME")
    return (Path(vibe_home).expanduser() if vibe_home else Path.home() / ".vibe") / "plugins"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugins_dir", nargs="?", type=Path, help="Vibe plugins directory")
    parser.add_argument("--plugins-dir", dest="plugins_dir_option", type=Path,
                        help="Vibe plugins directory (defaults to ~/.vibe/plugins)")
    parser.add_argument("--version", default=VERSION, help="GitHub release version to install")
    parser.add_argument("--archive", type=Path, help="Install from a previously downloaded Vibe release archive")
    parser.add_argument("--local", action="store_true", help="Install files from the current source checkout")
    args = parser.parse_args(argv)
    if args.plugins_dir and args.plugins_dir_option:
        parser.error("Choose either the positional plugins directory or --plugins-dir.")
    plugins_dir = (args.plugins_dir_option or args.plugins_dir or default_plugins_dir()).expanduser()
    try:
        if args.archive:
            result = install_archive(plugins_dir, args.archive.read_bytes(), args.version)
        elif args.local:
            manifest = json.loads((ROOT / "vibe/plugin.json").read_text(encoding="utf-8"))
            if manifest.get("version") != args.version:
                parser.error(f"--version must match the checkout manifest ({manifest.get('version')})")
            result = install(plugins_dir, ROOT / "vibe")
        else:
            result = install_archive(plugins_dir, download_release(args.version), args.version)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Installation failed: {error}\n")
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
