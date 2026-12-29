# Parametric Amp
[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
#### An LV2 plugin that plays parametric NAM models: one model, with the real knobs and switches of the amp

![The Parametric Amp pedal](resources/modgui/screenshot.png)

Made for [pi-Stomp](https://github.com/TreeFallSound/pi-stomp), the DIY multi-effects stompbox.

**This is a draft. It has never been compiled or run.**

## What it does
An ordinary NAM model captures an amp at one setting. A parametric model (`.pnam`) is trained on many settings, so you can turn its Gain or Treble as you would on the amp. You can make one with [ParaNAM Trainer](https://github.com/DLC86/ParaNAM-Trainer).

The plugin has eight generic knobs, which take on the names, ranges and switch positions of the model you load. Controls past the eighth stay at the model's default. When you turn a knob, the sound glides to the new setting over about 100 ms.

It is a separate plugin from Neural Amp Modeler, and the two can be installed side by side.

## Still to do
* Send the model's control names to the web UI. Until then, it hides all eight knobs
* Switch between Full and Lite safely while playing
* Support 96 kHz. For now, parametric models only sound right at the rate they were trained at, usually 48 kHz
* Measure CPU on a Pi 4 and a Pi 5
* Give `.pnam` files their own type in mod-ui
* Update the GitHub workflows, which still follow the original plugin's releases

## Building
You need CMake, a C++20 compiler and Python 3.

```bash
git submodule update --init --recursive
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

The plugin ends up in `build/parametric_amp.lv2`.

## Changing the artwork
`art/make_artwork.py` generates the pedal images from the originals in `art/original`. The hue is one number at the top. It needs Pillow, numpy and the Comfortaa Light font, which mod-ui ships:

```bash
python3 art/make_artwork.py <mod-ui>/html/fonts/comforta/Comfortaa-Light.ttf
```

To see the result with made-up models, run `python3 art/render_preview.py <mod-ui>`. It needs Google Chrome on macOS. Add `--screenshots` to update the plugin's own screenshot and thumbnail.

## License
This project is licensed under GPL-3.0. See `LICENCE.md` for the full license text and `CREDITS.md` for everyone whose work it includes.

It is a modified version of [neural-amp-modeler-lv2](https://github.com/mikeoliphant/neural-amp-modeler-lv2) by Mike Oliphant, and runs on [NeuralAudio-PNAM](https://github.com/DLC86/NeuralAudio-PNAM) by DLC86. It is not an official Neural Amp Modeler release.
