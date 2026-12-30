# games

Original games written for [gamekit](lib/gamekit/README.md),
the Pygame Zero-shaped game engine for OmniPython. Each game is one folder with
its script, pictures, sounds and music, and runs on a board with a framebuffer
screen and on a desktop:

```python
import gamekit

gamekit.run("games/slingshot_moon/slingshot_moon.py", size="display")
```

See [Gamekit packages](docs/how-it-works/gamekit-packaging.md) to build the
wheel or prepare packages for the board library index.

[Install and play on a desktop](docs/get-started/play-on-desktop.md) with
CPython. To play Slingshot Moon in desktop MicroPython, use
[play.sh](games/slingshot_moon/tools/play.sh).

Every game takes its playing field from the display it finds and draws at that
size, so nothing is scaled each frame.

| Game | Controls | State |
|---|---|---|
| [Slingshot Moon](games/slingshot_moon/DESIGN.md) | One button | Playable |
