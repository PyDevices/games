# games

Original games written for [gamekit](https://github.com/PyDevices/omnipython/tree/main/packages/gamekit),
the Pygame Zero-shaped game engine in OmniPython. Each game is one folder with
its script, pictures, sounds and music, and runs on a board with a framebuffer
screen and on a desktop:

```python
import gamekit

gamekit.run("slingshot_moon/slingshot_moon.py", size="display")
```

Every game takes its playing field from the display it finds and draws at that
size, so nothing is scaled each frame.

| Game | Controls | State |
|---|---|---|
| [Slingshot Moon](slingshot_moon/DESIGN.md) | One button | Playable |
