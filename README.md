# Parametric Amp

An LV2 plugin that plays parametric NAM models (`.pnam`): one model, with the real knobs and switches of the amp. Made for [pi-Stomp](https://github.com/TreeFallSound/pi-stomp).

![The Parametric Amp pedal](resources/modgui/screenshot.png)

**Draft: it has not been released.** It runs on a Pi 5 and a Pi 3A+. On a Pi 3, models with a Lite size leave far more room for other effects. Its eight knobs take on the names and ranges of the model you load.

## Models to try

- [5153 100W Blue](https://github.com/phillipmself/NamParametricPlugin/releases/tag/models-5153-v1): take the HyperWaveNet file
- [Peavey VTM 60](https://www.tone3000.com/tones/peavey-vtm-60-pnam-129875) and [Behringer Centaur](https://www.tone3000.com/tones/behringer-centaur-overdrive-aka-zentara-paranam-110828) on TONE3000, under "Custom"

Models based on A1, such as those from ParametricNAM, are not supported.

## Building

You need CMake, a C++20 compiler and Python 3.

```bash
git submodule update --init --recursive
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

Copy `build/parametric_amp.lv2` to `~/.lv2`.

## License

[GPL-3.0](LICENCE.md). A modified version of Mike Oliphant's [neural-amp-modeler-lv2](https://github.com/mikeoliphant/neural-amp-modeler-lv2), running on DLC86's [NeuralAudio-PNAM](https://github.com/DLC86/NeuralAudio-PNAM). Not an official Neural Amp Modeler release. See [CREDITS.md](CREDITS.md).
