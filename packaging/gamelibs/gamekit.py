# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Load the wheel's engine with its public package name."""


def _load_package():
    import sys
    from importlib.util import find_spec, spec_from_file_location

    module = sys.modules[__name__]
    engine = find_spec("_omnipython_gamelibs")
    package = spec_from_file_location(__name__, engine.origin, submodule_search_locations=[])
    # Keep the spec that owns the in-progress import so concurrent imports wait.
    __spec__.submodule_search_locations = package.submodule_search_locations
    __spec__.origin = package.origin
    __spec__.cached = package.cached
    __spec__.loader = package.loader
    module.__file__ = package.origin
    module.__cached__ = package.cached
    module.__package__ = __name__
    module.__path__ = package.submodule_search_locations
    module.__loader__ = package.loader
    package.loader.exec_module(module)


_load_package()
del _load_package
