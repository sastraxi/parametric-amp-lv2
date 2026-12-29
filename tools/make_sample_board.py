"""Builds a pedalboard with one snapshot per setting: input -> [overdrive ->] amp -> British 1960A cab -> outputs.

Usage: python3 tools/make_sample_board.py [--lite] <output folder> "<snapshot name>|<amp model>|Gain=7,Low=4[|<overdrive model>|Gain=3]" ...

--lite uses the small size of models that have one, as a Pi 3 needs. Knobs you leave out stay at the model's default. Switches take a position name: Bright=On.
Writes "models/", to go in the pedal's NAM Models folder, and "Parametric_Amps.pedalboard".
"""
import json
import pathlib
import shutil
import sys
import urllib.parse

AMP, CAB = "https://github.com/TreeFallSound/parametric-amp-lv2", "http://VeJaPlugins.com/plugins/Release/veja-1960-cab"
ON_PEDAL = "/home/pistomp/data/user-files/NAM Models/Parametric/"
NAME, SYMBOL = "Parametric Amps", "Parametric_Amps"
CAB_PORTS = {"Attenuation": 0.0, "Microphone": 5.0, "MicPos": 2.0}  # SM57, cap edge
PREFIXES = """@prefix atom:  <http://lv2plug.in/ns/ext/atom#> .
@prefix doap:  <http://usefulinc.com/ns/doap#> .
@prefix ingen: <http://drobilla.net/ns/ingen#> .
@prefix lv2:   <http://lv2plug.in/ns/lv2core#> .
@prefix mod:   <http://moddevices.com/ns/mod#> .
@prefix pedal: <http://moddevices.com/ns/modpedal#> .
@prefix pset:  <http://lv2plug.in/ns/ext/presets#> .
@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .
@prefix state: <http://lv2plug.in/ns/ext/state#> .
"""


def controls(path: pathlib.Path) -> list[dict]:
    """The model's knobs in the order the plugin shows them."""
    model = json.loads(path.read_text())
    if model.get("format") == "pnam":
        sys.exit(f"{path.name}: A1 parametric models are not supported")
    params = model.get("config", {}).get("params")
    if not params:
        sys.exit(f"{path.name}: not a parametric model")
    if model.get("extensions", {}).get("linear_volume"):
        sys.exit(f"{path.name}: Linear Volume is not handled here yet")
    for p in params:
        if "options" in p:  # newer files give each position its place on the switch
            options = sorted(p["options"], key=lambda o: o["index_sw"])
            p["enum_names"] = [o["name"] for o in options]
            p["default"] = [o["value"] for o in options].index(p["default"])
    return sorted(params, key=lambda p: p.get("index", 0))[:8]


def knobs(path: pathlib.Path, settings: str) -> dict[str, float]:
    wanted = dict(s.split("=", 1) for s in settings.split(",") if s)
    ports = {f"control_{i}": 0.5 for i in range(1, 9)}
    for i, p in enumerate(controls(path), 1):
        value = wanted.pop(p["name"], None)
        if p["type"] == "switch":
            index = p["enum_names"].index(value) if value else p["default"]
            ports[f"control_{i}"] = index / (len(p["enum_names"]) - 1)
        else:
            ports[f"control_{i}"] = ((float(value) if value else p["default"]) - p["min"]) / (p["max"] - p["min"])
    if wanted:
        sys.exit(f"{path.name}: no control called {', '.join(wanted)}; it has {', '.join(p['name'] for p in controls(path))}")
    return ports


def block(name: str, uri: str, number: int, x: int, audio: tuple[str, str], ports: dict[str, float], bypassed: bool) -> str:
    symbols = [*audio, *ports, ":bypass"]
    text = f"""
<{name}>
    ingen:canvasX {x}.0 ;
    ingen:canvasY 300.0 ;
    ingen:enabled {"false" if bypassed else "true"} ;
    ingen:polyphonic false ;
    mod:builderVersion 0 ;
    mod:releaseNumber 0 ;
    lv2:port {" , ".join(f"<{name}/{s}>" for s in symbols)} ;
    lv2:prototype <{uri}> ;
    pedal:instanceNumber {number} ;
    pedal:preset <> ;
    a ingen:Block .

<{name}/{audio[0]}> a lv2:AudioPort , lv2:InputPort .
<{name}/{audio[1]}> a lv2:AudioPort , lv2:OutputPort .
<{name}/:bypass> ingen:value {int(bypassed)} ; a lv2:ControlPort , lv2:InputPort .
"""
    return text + "".join(f"<{name}/{s}> ingen:value {v:f} ; a lv2:ControlPort , lv2:InputPort .\n" for s, v in ports.items())


def main() -> None:
    lite = "--lite" in sys.argv
    sys.argv = [a for a in sys.argv if a != "--lite"]
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[1])
    board, models = out / f"{SYMBOL}.pedalboard", out / "models"
    if out.exists():
        sys.exit(f"{out} already exists")
    for folder in (board, models):
        folder.mkdir(parents=True)

    specs = [(spec.split("|") + [""] * 4)[:5] for spec in sys.argv[2:]]
    drive = next(((file, settings) for *_, file, settings in specs if file), None)

    def load(file: str, settings: str) -> tuple[str, dict[str, float]]:
        source = pathlib.Path(file).expanduser()
        installed = source.stem + ".nam"  # mod-ui does not list .pnam files yet
        shutil.copyfile(source, models / installed)
        return installed, {"input_level": 0.0, "output_level": 0.0, "quality_scale": 0.0 if lite else 1.0, **knobs(source, settings)}

    def state(model: tuple[str, dict[str, float]], bypassed: bool = False) -> dict:
        return {**common, "bypassed": bypassed, "ports": model[1], "parameters": {f"{AMP}#model": [ON_PEDAL + model[0], "p"]}}

    common = {"bypassed": False, "preset": "", "bpm": 120.0, "bpb": 4.0}
    snapshots, blocks = [], {}
    for name, file, settings, drive_file, drive_settings in specs:
        data = {"amp": state(load(file, settings)), "cab": {**common, "ports": CAB_PORTS, "parameters": {}}}
        if drive:
            # Off, it keeps its model loaded, so switching it on is instant.
            data["drive"] = state(load(drive_file or drive[0], drive_settings if drive_file else drive[1]), bypassed=not drive_file)
        snapshots.append({"name": name, "data": data})
        blocks = blocks or data

    chain = [("drive", "input", "output")] * bool(drive) + [("amp", "input", "output"), ("cab", "In", "Out")]
    arcs, source = [], "capture_1"
    for block_name, into, out_of in chain:
        arcs.append((source, f"{block_name}/{into}"))
        source = f"{block_name}/{out_of}"
    arcs += [(source, "playback_1"), (source, "playback_2")]
    jacks = [("capture_1", "Input", 5), ("capture_2", "Input", 6), ("playback_1", "Output", 7), ("playback_2", "Output", 8)]
    transport = [(":bpb", 4, 0), (":bpm", 120, 1), (":rolling", 0, 2)]
    ttl = PREFIXES + "".join(f"\n_:b{i} ingen:tail <{a}> ; ingen:head <{b}> .\n" for i, (a, b) in enumerate(arcs, 1))
    numbers = {"amp": 1, "cab": 2, "drive": 3}
    for x, (block_name, into, out_of) in enumerate(chain):
        data = blocks[block_name]
        ttl += block(block_name, CAB if block_name == "cab" else AMP, numbers[block_name], 350 + 700 * x, (into, out_of), data["ports"], data["bypassed"])
    ttl += "".join(f"\n<{s}> ingen:value {v} ; lv2:index {i} ; a lv2:ControlPort , lv2:InputPort .\n" for s, v, i in transport)
    ttl += "".join(f'\n<{s}> lv2:index {i} ; lv2:name "{s}" ; lv2:symbol "{s}" ; a lv2:AudioPort , lv2:{d}Port .\n' for s, d, i in jacks)
    ttl += f"""
<>
    doap:name "{NAME}" ;
    pedal:unitName "Unknown" ;
    pedal:unitModel "None" ;
    pedal:width 2700 ;
    pedal:height 900 ;
    pedal:addressings <addressings.json> ;
    pedal:version 1 ;
    ingen:polyphony 1 ;
    ingen:arc {" , ".join(f"_:b{i}" for i in range(1, len(arcs) + 1))} ;
    ingen:block {" , ".join(f"<{name}>" for name, *_ in chain)} ;
    lv2:port {" , ".join(f"<{p[0]}>" for p in [*transport, *jacks])} ;
    lv2:extensionData <http://lv2plug.in/ns/ext/state#interface> ;
    a lv2:Plugin , ingen:Graph , pedal:Pedalboard .
"""
    (board / f"{SYMBOL}.ttl").write_text(ttl)
    (board / "manifest.ttl").write_text(PREFIXES + f"\n<{SYMBOL}.ttl>\n    lv2:prototype ingen:GraphPrototype ;\n    a lv2:Plugin , ingen:Graph , pedal:Pedalboard ;\n    rdfs:seeAlso <{SYMBOL}.ttl> .\n")
    (board / "addressings.json").write_text('{\n    "/bpm": []\n}')
    (board / "snapshots.json").write_text(json.dumps({"current": 0, "snapshots": snapshots}, indent=4))

    for block_name, *_ in chain:
        folder, uri, saved = board / f"effect-{numbers[block_name]}", CAB if block_name == "cab" else AMP, ""
        folder.mkdir(exist_ok=True)
        if block_name != "cab":
            path = pathlib.PurePosixPath(blocks[block_name]["parameters"][f"{AMP}#model"][0])
            link = folder / path.name  # mod-host saves a link beside the state, as here
            link.symlink_to(path)
            saved = f"<{AMP}#model> <{urllib.parse.quote(path.name)}>"
        (folder / "manifest.ttl").write_text(PREFIXES + f"\n<effect.ttl>\n    lv2:appliesTo <{uri}> ;\n    a pset:Preset ;\n    rdfs:seeAlso <effect.ttl> .\n")
        (folder / "effect.ttl").write_text(PREFIXES + f"\n<>\n    a pset:Preset ;\n    lv2:appliesTo <{uri}> ;\n    state:state [ {saved} ] .\n")
    print(f"{board}: {len(snapshots)} snapshots")


if __name__ == "__main__":
    main()
