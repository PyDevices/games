# Audio tools

Everything in `sounds/` is rendered by these scripts, which write the same bytes every time.
`make_music.py` writes the theme into `music/alt/`, which git ignores; `music/theme.ogg`, the copy
the game plays, is that file encoded as Ogg Vorbis:

```sh
ffmpeg -i music/alt/theme.wav -c:a libvorbis -b:a 160k music/theme.ogg
```

`check_audio.py`, `make_mix_demo.py` and the plots read `music/alt/`, so run `make_music.py`
first. Their output, and `contact_sheet.py`'s, goes to `tools/shots/`, which git also ignores. Run them with a CPython that has numpy, scipy, soundfile and the PyDevices audio
libraries installed.

| Script | Does |
|---|---|
| `make_music.py` | the theme and its 22.05 kHz mono copy (about 45 s); `--stems DIR` also saves each part |
| `make_sounds.py` | the eleven effects and their variants into `sounds/` (a few seconds) |
| `make_mix_demo.py` | 20 s of the theme with a run of effects over it, `shots/audio/mix_demo.wav` |
| `check_audio.py` | rate, depth, peak, DC, length, edges, catch and mote pitches, loop seam, scale; `--self-test` plants a fault for each check |
| `plot_all.py PLOTTER` | a plot of every file into `shots/audio/` with the plotter you give, and the theme's sections and loop join |

The theme is D major pentatonic (D E F# A B) at 98 beats a minute, 32 bars, 78.37 s. A WAV
loads fastest when it is 44.1 kHz stereo, which is what gamekit's mixer runs at; the
reduced copy in `music/alt/` is a third the size but gamekit converts it sample by sample in
Python each time the track starts.

## Draw profiler

From the game directory, run a seed-17 demo on an in-memory 800×480
canvas with Linux MicroPython. `OMNIPYTHON` is a checkout of OmniPython.

```sh
export MICROPYPATH=".:.frozen:$OMNIPYTHON/packages/gamekit:$OMNIPYTHON/lib"
timeout 45s micropython -X heapsize=32M tools/profile_draw.py
```

The clock advances 1/60 s per frame. Timings exclude audio, display flip,
and startup. A second run counts framebuffer operations and counts each
batch of directly stamped dots as one submission. A third measures
`_read_score` on frames with a changed score or chain. The allocation
check drives 2,000 synthetic score changes with collection disabled
within each block of 100. Pass a source directory as the final argument
to profile another revision with the same art.
