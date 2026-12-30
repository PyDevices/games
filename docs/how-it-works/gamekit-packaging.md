# Gamekit packages

Build `omnipython-gamelibs` from the checkout with `python -m build`. The
wheel installs the `gamekit` package from [lib/gamekit](../../lib/gamekit),
including its type stubs and the internal pygame stand-in that `gamekit.run()`
offers to desktop games.

The board library index uses [lib/manifest.py](../../lib/manifest.py) for
`gamelibs` and [the compatibility manifest](../../packages/gamelibs-compat/manifest.py)
for `gamelibs-compat`. Both use the dependencies listed in
[mip-split.toml](../../mip-split.toml). Install `gamelibs-compat` on a board to
add the top-level `pgzrun`, `pgzero`, `pygame`, and `enum` imports.

The [launcher](../../games/launcher/package.json) and
[Slingshot Moon](../../games/slingshot_moon/package.json) each install into
`games/` and depend on `gamelibs`. Each package lists its scripts and art or
audio with paths relative to its own manifest.

The separate `omnipython-games` distribution installs the launcher and
Slingshot Moon for CPython. It uses the file lists in those same manifests and
depends on `omnipython-gamelibs`. See [Play on a desktop](../get-started/play-on-desktop.md)
for the install and launch commands.
