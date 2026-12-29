# Parametric Amp

An LV2 plugin that plays parametric NAM models (`.pnam`): one model with the real knobs and switches of the amp. Built for pi-Stomp.

It is a modified version of Mike Oliphant's [neural-amp-modeler-lv2](https://github.com/mikeoliphant/neural-amp-modeler-lv2), running on DLC86's parametric engine, [NeuralAudio-PNAM](https://github.com/DLC86/NeuralAudio-PNAM). It is a separate plugin with its own ID, and installs alongside the original. It is not an official Neural Amp Modeler release.

**Status: draft. It has never been compiled or run.**

## How it works

- `control_1` to `control_8` run from 0 to 1. The plugin maps each one to the range or switch positions of the model's control at that place. Controls past the eighth stay at the model's default.
- When a knob moves, the worker thread computes the new weights. The audio thread only copies them in, and the engine glides to them over about 100 ms.
- The web UI reads the model's control names, ranges and positions as JSON from the `#controls` property.

## To do

- Publish `#controls` from the plugin. Until then the web UI hides all eight knobs.
- Change Full/Lite on the worker thread. The engine does not support changing it during audio.
- Handle 96 kHz: the engine does not correct the sample rate of parametric models.
- Measure CPU on a Pi 4 and a Pi 5 while sweeping a knob.
- Give `.pnam` its own file type in mod-ui.
- Update the GitHub workflows, which still follow the original plugin's releases.

## Build

```bash
git submodule update --init --recursive
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

CMake needs Python 3: the engine patches its NAM Core submodule while configuring. The plugin ends up in `build/parametric_amp.lv2`.

## Artwork

`art/make_artwork.py` generates the pedal images from `art/original`; the hue is one number at the top. `art/render_preview.py` renders the pedal in headless Chrome with made-up models. Add `--screenshots` to refresh the plugin's screenshot and thumbnail.

## Licence

GPL-3.0, like the plugin it is based on. See [LICENCE.md](LICENCE.md) and [CREDITS.md](CREDITS.md).
