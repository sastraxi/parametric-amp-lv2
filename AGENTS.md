# Parametric Amp

An LV2 plugin for guitar pedals: it plays parametric NAM models, where one model carries the real knobs and switches of the amp. C++ that runs inside mod-host on a Raspberry Pi 4 or 5, plus the pedal the player sees in mod-ui.

It is a modified copy of Mike Oliphant's `neural-amp-modeler-lv2`, with his history underneath. It is a separate plugin: players can have both on one board.

**Status: draft. It runs on Pi 5 and Pi 3A+ pi-Stomps. It has not been released, or tried on a Pi 4.** Update this and `README.md` when that changes.

| Neighbour | Role | Source |
| --- | --- | --- |
| NeuralAudio-PNAM | The engine: loads models, computes weights, runs the network. Submodule, pinned to a commit | `DLC86/NeuralAudio-PNAM` |
| neural-amp-modeler-lv2 | What this is based on; the `upstream` remote | `mikeoliphant/neural-amp-modeler-lv2` |
| ParaNAM Trainer | Makes the `.pnam` files; defines the format | `DLC86/ParaNAM-Trainer` |
| mod-host | Loads the plugin; runs its audio and worker threads | `TreeFallSound/mod-host` |
| mod-ui | Draws the pedal; saves boards and snapshots; lists model files | `TreeFallSound/mod-ui` |
| pi-stomp | The pedal's own LCD and controls | `TreeFallSound/pi-stomp` |
| pi-gen-pistomp | Builds the OS image and its packages | `TreeFallSound/pi-gen-pistomp` |

If the cause is in a neighbour, say so instead of working around it here.

## Commands

```bash
git submodule update --init --recursive          # first, and after the engine pin moves
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release   # needs Python 3
cmake --build build                              # writes build/parametric_amp.lv2
python3 art/make_artwork.py <mod-ui>/html/fonts/comforta/Comfortaa-Light.ttf
python3 art/render_preview.py <mod-ui>           # writes art/preview/shot.png; needs Google Chrome on macOS
```

`tests/together.cpp` loads several NAM plugins into one process, as mod-host does. Build and run it on Linux with the stock plugin and this one, in both orders, before installing a new build on a pedal; its first lines say how. `tests/on_pedal.py` then checks the sample board on the pedal, with real audio and a dropout count. The preview uses made-up models and does not load the plugin.

`tests/engine_bench.cpp` (configure with `-DBUILD_ENGINE_BENCH=ON`) times the engine alone, reads the CPU's counters, and saves the output so two kernels can be compared with `cmp`. On a Pi 3A+ at 256 frames, Full takes 24% of a block holding still and 32% sweeping, and Lite 5% and 8%. Compare cycles, not microseconds: a Pi 3A+ slows down at 60 °C.

## Where things live

| Path | What |
| --- | --- |
| `src/nam_plugin.cpp` | Everything the plugin does: model loading, knobs, audio, saved state |
| `src/nam_lv2.cpp` | LV2 entry points |
| `deps/NeuralAudio/deps/NeuralAmpModelerCore/tools/a53_kernel.py` | Generates the Pi 3 kernels; its docstring says what the CPU can and cannot do at once |
| `resources/*.ttl.in` | What hosts read: ports, properties, plugin ID. CMake fills them in |
| `resources/modgui/` | The pedal in mod-ui. `script.js` names the knobs |
| `art/` | Generates the pedal images from `art/original/` |

## To do

- Publish our forks of the engine and NAM Core (branch `a53-kernel` in both submodules), point `.gitmodules` at them, and offer the changes to DLC86. Until then a fresh clone cannot fetch the pinned commits.
- Handle 96 kHz. The engine does not correct the sample rate of parametric models.
- Measure CPU on a Pi 4, and again on a Pi 5: the smaller history buffers are only measured on a Pi 3A+. Before them, the 5153 model took 5% of a 64-frame block on a Pi 5 holding still and 7% with every knob sweeping.
- Show the model's knob names on pi-Stomp's LCD, which still says "Control 1".
- Give `.pnam` its own file type in mod-ui.
- Rework the GitHub workflows, which still follow upstream's releases.

## Agent behaviour

- **Stay consistent with the existing architecture.** Extend what's there before adding something new.
- **When the design space is ambiguous, ask; don't guess.** Unwinding a guess costs far more than answering a question.
- **Start from the player's experience**, not the code's.
- **Keep the diff against upstream small.** We merge Mike's updates, so don't reformat or rename his code.

### Rules

- **The audio thread never allocates, locks, throws or does I/O.** That covers `process()` and `work_response()`. Loading, computing weights and freeing belong in `work()`.
- **Use `PrepareControlValues` and `CommitPrepared`, never `SetControlValues`, once a model is playing.** The simple call can allocate and throw. `src/CMakeLists.txt` turns on the engine option they need.
- **Quality is Full or Lite, nothing between.** Changing it reloads the model on the worker. Never call `SetQualityScaleFactor` on a playing model.
- **One weight update in flight at a time.** The worker and the audio thread share one buffer, and fast knob moves collapse to the latest position.
- **Export nothing but `lv2_descriptor`.** Every NAM plugin carries the same library, and exported copies get merged inside mod-host. That aborts it and sends the pedal to recovery. `src/exports.map` prevents it.
- **The plugin ID is permanent once released.** Saved boards refer to it. It is set once, in `CMakeLists.txt`. The same goes for port symbols and `#model`; pi-stomp finds the loaded file by that ending.
- **Port order in the TTL is the member order of `Ports`.** `connect_port` writes by index. Add ports at the end of both.
- **Never reset knobs when a model loads.** Snapshots send knob values before the file, so a reset would wipe them. Only a player picking a file may do that.
- **Styles in mod-ui are global.** Scope every rule under `.mod-pedal-parametric-amp`, or it will restyle other plugins.
- **Don't edit generated images.** Change `art/make_artwork.py` and run it.
- **No A1 parametric models.** Faverooo's ParametricNAM files are also called `.pnam`, but hold an A1 network (`"format": "pnam"`). The engine can play them; we refuse them on load.
- **Never bundle models.** Link to them: their licences rarely allow redistribution.
- **Pin the engine to a commit.** The fork and the format change quickly. Read its diff before moving the pin.
- **The engine patches its own NAM Core submodule when CMake configures.** Those changes are expected; don't commit them.
- **Kernel changes are bit-identical unless agreed otherwise.** Check with `engine_bench` against the previous build, still and sweeping, Full and Lite.
- **CPU claims need a Pi.** Measure on a Pi 4 and a Pi 5 while sweeping a knob, which is the worst case.

### Writing code here

Match the file you're editing: its naming, its tabs, its purpose.

**Comments must be earned, terse, and evergreen.** Write one only to state a constraint the code cannot show. Never narrate what the next line does or justify your change to the reviewer. If a comment explains *what*, delete it and fix the name instead.

Same for prose: answer the question, skip the preamble. In Markdown, never wrap lines by hand: one paragraph or bullet per line.

## Pull requests

Under 250 words. Focus on motivation; don't restate the code.

- `## Why`: the problem as the player or developer meets it, and why this approach.
- `## Reviewers`: what to try on a pedal, what was and wasn't tested, and any risk the diff doesn't show.
- Screenshots for any UI change.

## Licence

GPL-3.0, inherited from upstream. Keep existing copyright notices, and add anyone whose code or art you bring in to `CREDITS.md`.
