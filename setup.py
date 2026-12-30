# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Build the runtime and public stub packages from the same sources."""

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.editable_wheel import editable_wheel


class BuildPy(build_py):
    """Install only stub data under the PEP 561 package name."""

    def find_package_modules(self, package, package_dir):
        if package == "gamekit-stubs":
            return []
        return super().find_package_modules(package, package_dir)


class EditableWheel(editable_wheel):
    """Expose the source package directly to Python and type checkers."""

    def finalize_options(self):
        distribution = self.distribution
        distribution.packages = ["gamekit"]
        distribution.py_modules = []
        distribution.package_dir = {"": "lib"}
        distribution.package_data = {"gamekit": distribution.package_data["gamekit-stubs"]}
        super().finalize_options()


setup(
    cmdclass={"build_py": BuildPy, "editable_wheel": EditableWheel},
    # A checkout may still have the old gamekit/ in setuptools' default build tree.
    options={"build": {"build_base": "build/gamelibs"}},
)
