"""Run the launcher checks without pytest from the games directory."""

import sys

sys.path.insert(0, ".")

import test_catalog
import test_layout

for tests in (test_catalog, test_layout):
    for name in sorted(dir(tests)):
        if name.startswith("test_"):
            getattr(tests, name)()
            print("PASS", name)
