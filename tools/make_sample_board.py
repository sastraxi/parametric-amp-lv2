"""Builds a pedalboard with one snapshot per setting: input -> Parametric Amp -> British 1960A cab -> outputs.

Usage: python3 tools/make_sample_board.py <output folder> "<snapshot name>|<model file>|Gain=7,Low=4" ...

Knobs you leave out stay at the model's default. Switches take a position name: Bright=On.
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
    if model.get("extensions", {}).get("linear_volume") or any("options" in p for p in params):
        sys.exit(f"{path.name}: Linear Volume and reordered switches are not handled here yet")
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


def block(name: str, uri: str, number: int, x: int, audio: tuple[str, str], ports: dict[str, float]) -> str:
    symbols = [*audio, *ports, ":bypass"]
    text = f"""
<{name}>
    ingen:canvasX {x}.0 ;
    ingen:canvasY 300.0 ;
    ingen:enabled true ;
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
<{name}/:bypass> ingen:value 0 ; a lv2:ControlPort , lv2:InputPort .
"""
    return text + "".join(f"<{name}/{s}> ingen:value {v:f} ; a lv2:ControlPort , lv2:InputPort .\n" for s, v in ports.items())


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[1])
    board, models = out / f"{SYMBOL}.pedalboard", out / "models"
    for folder in (board / "effect-1", board / "effect-2", models):
        folder.mkdir(parents=True, exist_ok=True)

    snapshots, first = [], None
    for spec in sys.argv[2:]:
        name, file, settings = (spec.split("|") + [""])[:3]
        source = pathlib.Path(file).expanduser()
        installed = source.stem + ".nam"  # mod-ui does not list .pnam files yet
        shutil.copyfile(source, models / installed)
        ports = {"input_level": 0.0, "output_level": 0.0, "quality_scale": 1.0, **knobs(source, settings)}
        first = first or (installed, ports)
        common = {"bypassed": False, "preset": "", "bpm": 120.0, "bpb": 4.0}
        snapshots.append({"name": name, "data": {
            "parametric_amp": {**common, "ports": ports, "parameters": {f"{AMP}#model": [ON_PEDAL + installed, "p"]}},
            "cab": {**common, "ports": CAB_PORTS, "parameters": {}},
        }})
    assert first is not None
    installed, ports = first

    arcs = [("capture_1", "parametric_amp/input"), ("parametric_amp/output", "cab/In"), ("cab/Out", "playback_1"), ("cab/Out", "playback_2")]
    jacks = [("capture_1", "Input", 5), ("capture_2", "Input", 6), ("playback_1", "Output", 7), ("playback_2", "Output", 8)]
    transport = [(":bpb", 4, 0), (":bpm", 120, 1), (":rolling", 0, 2)]
    ttl = PREFIXES + "".join(f"\n_:b{i} ingen:tail <{a}> ; ingen:head <{b}> .\n" for i, (a, b) in enumerate(arcs, 1))
    ttl += block("parametric_amp", AMP, 1, 500, ("input", "output"), ports) + block("cab", CAB, 2, 1250, ("In", "Out"), CAB_PORTS)
    ttl += "".join(f"\n<{s}> ingen:value {v} ; lv2:index {i} ; a lv2:ControlPort , lv2:InputPort .\n" for s, v, i in transport)
    ttl += "".join(f'\n<{s}> lv2:index {i} ; lv2:name "{s}" ; lv2:symbol "{s}" ; a lv2:AudioPort , lv2:{d}Port .\n' for s, d, i in jacks)
    ttl += f"""
<>
    doap:name "{NAME}" ;
    pedal:unitName "Unknown" ;
    pedal:unitModel "None" ;
    pedal:width 1900 ;
    pedal:height 900 ;
    pedal:addressings <addressings.json> ;
    pedal:version 1 ;
    ingen:polyphony 1 ;
    ingen:arc {" , ".join(f"_:b{i}" for i in range(1, len(arcs) + 1))} ;
    ingen:block <parametric_amp> , <cab> ;
    lv2:port {" , ".join(f"<{p[0]}>" for p in [*transport, *jacks])} ;
    lv2:extensionData <http://lv2plug.in/ns/ext/state#interface> ;
    a lv2:Plugin , ingen:Graph , pedal:Pedalboard .
"""
    (board / f"{SYMBOL}.ttl").write_text(ttl)
    (board / "manifest.ttl").write_text(PREFIXES + f"\n<{SYMBOL}.ttl>\n    lv2:prototype ingen:GraphPrototype ;\n    a lv2:Plugin , ingen:Graph , pedal:Pedalboard ;\n    rdfs:seeAlso <{SYMBOL}.ttl> .\n")
    (board / "addressings.json").write_text('{\n    "/bpm": []\n}')
    (board / "snapshots.json").write_text(json.dumps({"current": 0, "snapshots": snapshots}, indent=4))

    link = board / "effect-1" / installed  # mod-host saves a link beside the state, as here
    link.unlink(missing_ok=True)
    link.symlink_to(ON_PEDAL + installed)
    for number, uri, saved in ((1, AMP, f"<{AMP}#model> <{urllib.parse.quote(installed)}>"), (2, CAB, "")):
        folder = board / f"effect-{number}"
        (folder / "manifest.ttl").write_text(PREFIXES + f"\n<effect.ttl>\n    lv2:appliesTo <{uri}> ;\n    a pset:Preset ;\n    rdfs:seeAlso <effect.ttl> .\n")
        (folder / "effect.ttl").write_text(PREFIXES + f"\n<>\n    a pset:Preset ;\n    lv2:appliesTo <{uri}> ;\n    state:state [ {saved} ] .\n")
    print(f"{board}: {len(snapshots)} snapshots")


if __name__ == "__main__":
    main()
