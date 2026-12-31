# Play on a desktop

Install the games and the OmniPython desktop runtime with Python 3.11 or newer.

```sh
python -m pip install omnipython-desktop omnipython-games
```

Open the graphical catalog.

```sh
python -m games.launcher.menu
```

The catalog shows the Slingshot Moon card. To play, open the game directly.

```sh
python -m games.slingshot_moon.slingshot_moon
```

On a keyboard, press Space to dismiss the controls card. Hold Space to swing
and release it to fly. Press Esc to leave.

Slingshot Moon keeps scores in your user data folder so they survive game updates.
