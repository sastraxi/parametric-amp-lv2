"""Steps through the sample board on a pedal and checks each snapshot: right model, right knobs, real sound, no dropouts.

Run on the pedal, beside a built probe, with mod-ui's Python (Tornado 4.3):
    /opt/pistomp/venvs/mod-ui/bin/python on_pedal.py [seconds per snapshot] [snapshot numbers, e.g. 3,4,3]

Loads the board made by tools/make_sample_board.py and mutes the outputs while it runs.
"""
import json, os, subprocess, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from tornado import gen, ioloop, websocket
os.environ["JACK_PROMISCUOUS_SERVER"] = "jack"; HOLD = float(sys.argv[1]) if len(sys.argv) > 1 else 3; ORDER = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(8)
B = "/home/pistomp/data/.pedalboards/Parametric_Amps.pedalboard"; snaps = json.load(open(B + "/snapshots.json"))["snapshots"]
FIRST = {"5153 100W Blue.nam": ["Gain", "Low", "Mid"], "Peavey VTM 60.nam": ["PRE", "LOW", "MID"], "Rivera KR7.nam": ["Gain-Boost", "Treble", "Middle"], "Behringer Centaur.nam": ["Gain", "Treble", "Output"]}
box, seen, vals, lines, pool = [], {}, {}, [], ThreadPoolExecutor(1)
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
def http(p, d=None): return urllib.request.urlopen("http://localhost" + p, data=urllib.parse.urlencode(d).encode() if d else None, timeout=40).read().decode()
def got(m):
    if m is None: return
    if m.startswith("data_ready"): box[0].write_message(m)
    k = m.split(" ", 5)
    if k[0] == "patch_set" and m.startswith("patch_set /graph/"): seen.setdefault((k[1][7:], k[3].split("#")[-1]), []).append((time.time(), k[5] if len(k) > 5 else ""))
    if k[0] == "param_set": vals[(k[1][7:], k[2])] = float(k[3])
def reader(p):
    for l in p.stdout: lines.append((time.time(), [float(x) for x in l.split()]))
@gen.coroutine
def main():
    fails = []; pid = sh("systemctl show -p MainPID --value mod-host")
    box.append((yield websocket.websocket_connect("ws://localhost/websocket", on_message_callback=lambda m: ioloop.IOLoop.current().add_callback(got, m)))); yield gen.sleep(1); seen.clear()
    t = time.time(); yield pool.submit(http, "/reset"); yield gen.sleep(.3); vals.clear(); seen.clear(); r = yield pool.submit(http, "/pedalboard/load_bundle/", {"bundlepath": B})
    for _ in range(60):
        if all(any(v.startswith('{"con') for _, v in seen.get((b, "controls"), [])) for b in ("amp", "drive")): break
        yield gen.sleep(.25)
    else: fails.append("models did not load")
    print("board loaded, both models ready after %.1fs %s" % (time.time() - t, r))
    outs = [l.split() for l in sh("for p in 1 2; do for c in $(jack_lsp -c system:playback_$p | tail -n +2); do echo $c system:playback_$p; done; done").splitlines()]
    for a, b in outs: sh("jack_disconnect %s %s" % (a, b))
    try:
        p = subprocess.Popen(["./probe", "effect_3:input", "effect_2:Out", "600"], stdout=subprocess.PIPE, text=True); threading.Thread(target=reader, args=(p,), daemon=True).start(); yield gen.sleep(2)
        print("%-16s %-9s %8s %6s %11s %12s %9s" % ("snapshot", "knobs ok", "level", "peak", "xruns:switch", "xruns:steady", "DSP load"))
        for i in ORDER:
            s = snaps[i]; t = time.time(); yield pool.submit(http, "/snapshot/load?id=%d" % i); yield gen.sleep(HOLD + 1.2)
            w = [l for x, l in lines if t <= x < t + 1.2]; q = [l for x, l in lines if x >= t + 1.2]; ok = True
            for b in ("amp", "drive"):
                model = os.path.basename(list(s["data"][b]["parameters"].values())[0][0]); d = json.loads(seen[(b, "controls")][-1][1]); names = [c["name"] for c in d.get("controls", [])]
                ok &= names[:3] == FIRST[model] and os.path.basename(seen[(b, "model")][-1][1]) == model
            ok &= all(abs(vals.get(("amp", k), v) - v) < 1e-3 for k, v in s["data"]["amp"]["ports"].items())
            rms = (sum(l[1] ** 2 for l in q) / max(1, len(q))) ** .5; xs, xq = sum(l[3] for l in w), sum(l[3] for l in q)
            if not ok: fails.append(s["name"] + ": wrong model or knobs")
            if rms < 1e-3 or any(l[5] for l in q): fails.append(s["name"] + ": no sound, or bad samples")
            if xq: fails.append(s["name"] + ": %d dropouts while steady" % xq)
            print("%-16s %-9s %8.4f %6.3f %11d %12d %8.0f%%" % (s["name"], ok, rms, max(l[2] for l in q), xs, xq, max(l[4] for l in q)))
        p.terminate()
    finally:
        for a, b in outs: sh("jack_connect %s %s" % (a, b))
    if sh("systemctl show -p MainPID --value mod-host") != pid: fails.append("AUDIO ENGINE RESTARTED")
    print("mod-host RSS %s kB, %s, %s" % (sh("ps -o rss= -p " + pid), sh("vcgencmd get_throttled"), sh("vcgencmd measure_temp"))); print(sh("free -m | sed -n 2,3p")); print("FAILED: " + "; ".join(fails) if fails else "PASSED")
ioloop.IOLoop.current().run_sync(main)
