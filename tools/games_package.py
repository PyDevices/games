# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Stage and audit the desktop games distribution from the board manifests."""

import argparse
import json
from pathlib import Path
from shutil import copyfile
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GAMES = ROOT / "games"
NAME = "omnipython_games"


def runtime_files() -> dict[str, Path]:
    """Map each package path to its source in the checkout."""
    files = {}
    for folder in ("launcher", "slingshot_moon"):
        manifest = GAMES / folder / "package.json"
        package = json.loads(manifest.read_text(encoding="utf-8"))
        if package["target"] != "games":
            raise ValueError(f"{manifest}: expected target games")
        for destination, source in package["urls"]:
            path = Path(destination)
            if path.as_posix() != destination or (
                destination != "__init__.py"
                and (path.parts[:1] != (folder,) or ".." in path.parts)
            ):
                raise ValueError(f"{manifest}: invalid runtime path {destination!r}")
            name = f"games/{destination}"
            source_path = (manifest.parent / source).resolve()
            if source_path != GAMES / destination or not source_path.is_file():
                raise ValueError(f"{manifest}: invalid source {source!r} for {name}")
            if name in files and name != "games/__init__.py":
                raise ValueError(f"{manifest}: duplicate runtime path {name}")
            files[name] = source_path
    return files


def stage(folder: Path, files: dict[str, Path]) -> None:
    """Copy only the runtime files and build inputs into a fresh directory."""
    config = ROOT / "packaging" / "games"
    inputs = {
        "LICENSE": ROOT / "LICENSE",
        "VERSION": ROOT / "VERSION",
        "README.md": ROOT / "docs" / "get-started" / "play-on-desktop.md",
        "pyproject.toml": config / "pyproject.toml",
        "MANIFEST.in": config / "MANIFEST.in",
    }
    folder.mkdir(parents=True)
    for name, source in (files | inputs).items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)
    print(f"Staged {len(files)} runtime files in {folder}")


def check_payload(archive: Path, names: list[str], read, prefix: str,
                  files: dict[str, Path], metadata: set[str]) -> None:
    """Require exactly the expected files and compare runtime bytes."""
    expected = {prefix + name for name in files.keys() | metadata}
    missing = expected - set(names)
    extra = set(names) - expected
    if missing or extra or len(names) != len(set(names)):
        raise ValueError(
            f"{archive.name}: missing {sorted(missing)}, unexpected {sorted(extra)}, "
            f"duplicate entries: {len(names) - len(set(names))}"
        )
    for name, source in files.items():
        if read(prefix + name) != source.read_bytes():
            raise ValueError(f"{archive.name}: runtime file differs from source: {name}")
    print(f"{archive.name}: verified {len(files)} runtime files and {len(metadata)} packaging files")


def check(folder: Path, version: str, files: dict[str, Path]) -> None:
    """Audit both archives before publishing."""
    stem = f"{NAME}-{version}"
    wheel = folder / f"{stem}-py3-none-any.whl"
    sdist = folder / f"{stem}.tar.gz"
    if set(folder.iterdir()) != {wheel, sdist}:
        raise ValueError(f"{folder}: expected only {wheel.name} and {sdist.name}")

    with zipfile.ZipFile(wheel) as contents:
        names = [entry.filename for entry in contents.infolist() if not entry.is_dir()]
        metadata = {
            f"{stem}.dist-info/{name}" for name in
            ("METADATA", "WHEEL", "RECORD", "top_level.txt", "licenses/LICENSE")
        }
        check_payload(wheel, names, contents.read, "", files, metadata)

    with tarfile.open(sdist) as contents:
        names = []
        for entry in contents:
            if not entry.isdir():
                if not entry.isfile():
                    raise ValueError(f"{sdist.name}: unexpected archive member {entry.name}")
                names.append(entry.name)
        metadata = {"LICENSE", "MANIFEST.in", "PKG-INFO", "README.md", "VERSION",
                    "pyproject.toml", "setup.cfg"}
        metadata.update(f"{NAME}.egg-info/{name}" for name in
                        ("PKG-INFO", "SOURCES.txt", "dependency_links.txt",
                         "requires.txt", "top_level.txt"))

        def read(name: str) -> bytes:
            with contents.extractfile(name) as member:
                return member.read()

        check_payload(sdist, names, read, f"{stem}/", files, metadata)


def main() -> None:
    """Run a staging or archive check command."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    staging = commands.add_parser("stage")
    staging.add_argument("folder", type=Path)
    staging.add_argument("--release-ref")
    audit = commands.add_parser("check")
    audit.add_argument("folder", type=Path)
    args = parser.parse_args()

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    try:
        if args.command == "stage":
            if args.release_ref is not None and args.release_ref != f"v{version}":
                raise ValueError(f"Expected release tag v{version}, got {args.release_ref!r}")
            stage(args.folder, runtime_files())
        else:
            check(args.folder, version, runtime_files())
    except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
