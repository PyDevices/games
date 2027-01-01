# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Prepare or check the dependency requirements and the versions mip reads."""

import argparse
import json
import re
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "dependency-floors.toml"
NOTICE = f"Requirements from {SOURCE}"


def replace_block(path, text, opening, closing, content):
    """Render one delimited block and keep the surrounding file."""
    lines = text.split("\n")
    if lines.count(opening) != 1 or lines.count(closing) != 1:
        raise ValueError(f"{path.relative_to(ROOT)}: expected one block starting with {opening!r}")
    start = lines.index(opening)
    end = lines.index(closing)
    if start >= end:
        raise ValueError(f"{path.relative_to(ROOT)}: misplaced block starting with {opening!r}")
    return "\n".join(lines[:start + 1] + [content] + lines[end:])


def outputs(floors):
    """Render the outputs consumed by builds, CI and readers."""
    minimum = floors["build"]["python"]
    build = json.dumps(floors["build"]["requirements"], ensure_ascii=False)
    graphics = floors["gamelibs"]["pygraphics"]
    for package, relative in (
        ("gamelibs", "pyproject.toml"),
        ("games", "packaging/games/pyproject.toml"),
    ):
        path = ROOT / relative
        text = path.read_text(encoding="utf-8")
        requirements = floors[package]["requirements"]
        if package == "gamelibs":
            requirements = [*requirements, graphics]
        dependencies = json.dumps(requirements, ensure_ascii=False)
        content = f'requires-python = ">={minimum}"\ndependencies = {dependencies}'
        if package == "gamelibs":
            audio = json.dumps(floors[package]["audio"], ensure_ascii=False)
            content += f"\n\n[project.optional-dependencies]\naudio = {audio}"
        text = replace_block(path, text, f"# {NOTICE}", "# End requirements", content)
        text = replace_block(path, text, f"# Build requirements from {SOURCE}",
                             "# End build requirements", f"requires = {build}")
        tomllib.loads(text)
        yield path, text

    # CI tests Gamekit against the published graphics floor and its own audio lock.
    yield ROOT / ".github" / "gamekit-requirements.txt", (
        f"# {NOTICE}\n{graphics}\n{floors['ci']['audio-pin']}\n"
    )

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    path = ROOT / "packages" / "gamelibs-compat" / "package.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["version"] = version
    yield path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"

    # The mip index refuses a release whose manifest metadata disagrees with VERSION.
    for relative in ("lib/manifest.py", "packages/gamelibs-compat/manifest.py"):
        path = ROOT / relative
        text, count = re.subn(r'^(    version=)"[^"]*"', rf'\g<1>"{version}"',
                              path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"{relative}: expected one version= line in metadata()")
        yield path, text

    for relative, text in (
        ("lib/gamekit/README.md", f"On Linux and Windows, install with CPython {minimum} or later:"),
        ("docs/get-started/play-on-desktop.md",
         f"Install the games and the OmniPython desktop runtime with Python {minimum} or newer."),
    ):
        path = ROOT / relative
        yield path, replace_block(path, path.read_text(encoding="utf-8"),
                                  f"<!-- {NOTICE} -->", "<!-- End requirements -->", f"\n{text}\n")


def main():
    """Check the checked-in outputs or refresh them for release preparation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "check"))
    args = parser.parse_args()

    try:
        with (ROOT / SOURCE).open("rb") as source:
            rendered = dict(outputs(tomllib.load(source)))
        stale = []
        for path, content in rendered.items():
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(str(path.relative_to(ROOT)))
                if args.command == "prepare":
                    path.write_text(content, encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")

    if stale and args.command == "check":
        parser.exit(1, "Stale release metadata: " + ", ".join(stale) +
                    "\nRun python tools/dependency_floors.py prepare\n")
    print("Updated " + ", ".join(stale) if stale else "Release metadata is current")


if __name__ == "__main__":
    main()
