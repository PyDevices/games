# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Check that release preparation keeps the mip compat version current."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMPAT = Path("packages/gamelibs-compat/package.json")
MANIFESTS = (Path("lib/manifest.py"), Path("packages/gamelibs-compat/manifest.py"))


class CompatVersion(unittest.TestCase):
    def test_check_rejects_stale_compat_version_and_prepare_updates_it(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in (
                "tools/dependency_floors.py",
                "dependency-floors.toml",
                "VERSION",
                "pyproject.toml",
                "packaging/games/pyproject.toml",
                ".github/gamekit-requirements.txt",
                "lib/gamekit/README.md",
                "docs/get-started/play-on-desktop.md",
                COMPAT,
                *MANIFESTS,
            ):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)

            script = root / "tools/dependency_floors.py"
            version = "0.11.2.dev1"
            (root / "VERSION").write_text(version + "\n", encoding="utf-8")

            stale = subprocess.run(
                [sys.executable, str(script), "check"], capture_output=True,
                text=True, timeout=10,
            )
            self.assertEqual(stale.returncode, 1, stale.stdout + stale.stderr)
            self.assertIn(COMPAT.as_posix(), stale.stderr)
            for relative in MANIFESTS:
                self.assertIn(relative.as_posix(), stale.stderr)

            manifest = root / COMPAT
            expected = json.loads(manifest.read_text(encoding="utf-8"))
            expected["version"] = version
            subprocess.run([sys.executable, str(script), "prepare"], check=True, timeout=10)
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8")), expected)
            for relative in MANIFESTS:
                self.assertIn(f'    version="{version}",', (root / relative).read_text(encoding="utf-8"))
            subprocess.run([sys.executable, str(script), "check"], check=True, timeout=10)
