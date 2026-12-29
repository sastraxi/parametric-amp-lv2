# Parametric Amp

An LV2 plugin that plays parametric NAM models (`.pnam`): one model, with the real knobs and switches of the amp. Made for [pi-Stomp](https://github.com/TreeFallSound/pi-stomp).

![The Parametric Amp pedal](resources/modgui/screenshot.png)

**Draft: it has never been compiled or run.** Its eight knobs take on the names and ranges of the model you load, but they stay hidden in the web UI until the plugin can send it those names.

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
