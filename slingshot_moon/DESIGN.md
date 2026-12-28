# Slingshot Moon: design

A one-button game for gamekit. You're a comet crossing a night sky. Hold the
button to swing round the nearest planet, let go to fling onward. Chain swings
to gather stardust and stay ahead of the dawn.

## The player's view

- **Hold** (space, a touch anywhere, a mouse button, a gamepad's A): if the
  comet is inside a planet's capture ring, it locks into a circle round that
  planet at its current distance, turning the way it was already heading, at
  its current speed.
- **Let go:** it leaves on the tangent, in a straight line. There is no
  gravity in free flight, so where you let go is the whole skill. Six dots
  preview the release tangent while you swing.
- **Stardust** sits in arcs round planets and in lines between them. The lines
  hint at a good release. Each mote scores; each new planet caught without
  touching the same one twice raises the chain multiplier.
- **The run ends** when the comet hits a planet or a moon, leaves the top or
  bottom of the sky, runs out of glow, or is caught by the dawn. The solid
  hit radius of a planet or moon is 85% of its painted body radius.
  - *Glow* drains in free flight (seven seconds from full) and refills on
    a catch. The tail's length shows it.
  - *The dawn* is a band of light that advances from the left, slowly at first
    and gains speed with distance. Circling one planet too long lets it catch you.
- **Score** is distance plus stardust times the chain. The best score is
  saved with gamekit's `storage` alongside a tally of how runs ended.

Screens: a title (the name, "Hold to swing. Let go to fly.", the best score),
play, and an end card (score, best, "new best" when it is). The title accepts a
press after a quarter second and the end card after half a second. Set
gamekit's `TITLE` and `CONTROLS` too.

## The sky

Generated as the comet travels, never stored whole.

- Planets come in six kinds. The next one is usually placed 3.8 to 6 units
  ahead in the middle 70% of the sky's height. Pairs with large capture rings
  can need more room. Neighbouring capture rings have a clear straight lane
  between them.
- The capture ring is the planet's radius times 1.6, plus one unit. The
  first dozen rings add another 0.4 units, which tapers to zero by planet 25.
  It shows as a faint dotted circle, brighter when the comet is inside it.
- After 20 planets, some carry a moon that circles inside the ring. After 40,
  gaps widen and small fast planets appear.
- The first three planets are laid out by hand as a tutorial: straight ahead,
  then up, then down, with a "HOLD" hint for up to 2.5 seconds on the first.
- The same seed gives the same sky, so a test can replay a run.

## Sized to the display

The game takes its field from the display it finds and draws 1:1. Nothing is
scaled each frame.

- gamekit supplies `WIDTH` and `HEIGHT` from the display when run with
  `size="display"`. On desktop, use `tools/play.sh [WIDTHxHEIGHT]` (default
  800x480), or set `OMNIPYTHON_WIDTH` and `OMNIPYTHON_HEIGHT` with the desktop
  board configuration.
- One **unit** is `HEIGHT / 12` pixels (40 at 480, 60 at 720). Every size,
  speed and distance in the game is in units. A wider display shows more sky
  ahead, not bigger sprites.
- Art is vector. Each picture is drawn once, at start, at the pixel size its
  unit size works out to, and kept. Nothing is rotated or scaled per frame
  except the comet's head, which may use pre-drawn headings (16 is enough).
- It must play at 320x240, 800x480, 1280x720 and 720x720, and in portrait
  (480x800), where the sky scrolls the same way and simply shows less ahead.

### Time and frame rate

The rules take fixed-point elapsed time and check collisions every 1/60 second
of play. Drawing interpolates the comet, dawn, and moons between completed
ticks, with one tick of visual latency. Frames longer than 100 ms contribute
only 100 ms of play time. The tail records a point every two rule ticks.

On desktop, `SLINGSHOT_FPS` caps presentation. With `SLINGSHOT_DEMO=17`, the
pilot samples its button at rule ticks and plays for 60 seconds of simulation,
then reports distance, score, and the observed frame rate.

## Performance budget

The first board is the ESP32-P4 Devkit. Its 800x480 panel refreshes at 59.9 Hz,
so one, two or three refreshes per frame give about 60, 30 or 20 fps. The
target is a steady 30 fps with sound, which gives each frame 33.4 ms. The
target at 1280x720 is also 30 fps.

Measured on that board at 800x480, in nanoseconds for each pixel of a sprite's
box:

| What is drawn | Cost |
|---|---|
| Fully transparent pixels | 20 |
| Fully opaque pixels of a sprite with an alpha plane | 70 |
| Partly transparent pixels (glows, soft edges, gradients to clear) | 300 |
| An opaque rectangle copy | 20 to 55 |
| A colour-keyed sprite | 55 to 100 |

A frame with nothing drawn costs 4.5 ms.

- Use the canvas to clear the sky and fill the solid dawn so a panel with
  hardware fills can use them.
- **Partly transparent pixels are the budget.** Art has hard, anti-aliased
  edges and opaque bodies: no halos, soft glows or wide feathered edges. Keep
  the partly transparent area on screen under 15,000 pixels (4.5 ms).
- **The dawn band can't be a gradient to clear**: 160x480 of it would cost
  23 ms. It is drawn already mixed with the sky colour, as an opaque picture,
  before anything that passes in front of it. Stars appear only ahead of
  its wavy front.
- Opaque sprite area on screen stays under 60,000 pixels (4 ms): about four
  planets at 800x480.
- At most 60 sprites on screen: about 24 stars in two drifting layers,
  4 planets, 2 moons, 16 motes, the comet with a tail of 8, the dawn band,
  the score. On a 1:1 canvas, submit retained bitmaps directly to the
  current framebuffer. Stamp a whole capture ring and the small star
  layer in one call each on ports with Viper.
- Use fixed pools for stars, motes, tail and planets. Update the score and
  chain by copying changed digits into reusable masks. Set title and end
  text when it changes. The rules take under 3 ms a frame.
- Sound effects are short WAVs held in memory. Music is the cheapest format
  that sounds right, measured on the board.

## Look and sound

The bar is a finished arcade game: painted-looking art with soft shading and
one palette, a real tune, and a sound for everything the player does.

- **Palette:** deep indigo sky, warm planets (amber, coral, teal, ice, moss,
  violet), a white-gold comet, a peach and rose dawn.
- **Pictures (SVG):** comet head and glow, tail segment, six planets (banded
  giant, cratered rock, ringed, ocean, lava, ice), moon, mote (two twinkle
  frames), two star sizes, dawn band, title lettering, end card.
- **Music:** one original looping track, 60 to 90 seconds, calm and
  propulsive: a soft arpeggio over a slow pad, in a pentatonic key so the
  effects always fit.
- **Effects:** catch (a soft bell, eight rising pitches for the chain),
  release (a short whoosh), mote (a tick that walks up the scale), crash,
  dawn warning (a low swell when it's close), fizzle (glow ran out), new best.

## Files

```
slingshot_moon/
  slingshot_moon.py   the game: gamekit.run("slingshot_moon.py", size="display")
  sky.py              the generator and the rules, no drawing (tested)
  images/ sounds/ music/
  tools/              scripts that render the audio and check the art
  tests/              the rules and the generator, on CPython and MicroPython
```
