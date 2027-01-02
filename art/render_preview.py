"""Renders the pedal in headless Chrome with mod-ui's own jQuery, Mustache and base styles.

Usage: python3 art/render_preview.py <mod-ui checkout>   writes art/preview/shot.png
The models are made up; nothing here loads the plugin.
"""
import json, pathlib, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
M = pathlib.Path(sys.argv[1]).resolve() / "html"; D = HERE.parent / "resources/modgui"; O = HERE / "preview"; O.mkdir(exist_ok=True)
css = (D/"stylesheet.css").read_text().replace("{{{ns}}}", "").replace("/resources/", D.as_uri()+"/").replace("url(/fonts", "url("+(M/"fonts").as_uri())
K = lambda n: dict(name=n, min=0, max=10); S = lambda n, *p: dict(name=n, positions=list(p))
cases = [("Plexi 5 knob.pnam", [K("Gain"), K("Bass"), K("Middle"), K("Treble"), S("Bright", "Off", "On")], [.8, .3, .6, .25, 1]),
         ("High Gain Head.pnam", [K("Gain"), K("Bass"), K("Middle"), K("Treble"), K("Presence"), K("Resonance Depth"), S("Channel", "Clean", "Crunch", "Lead"), K("Master Volume")], [.7, .5, .35, .6, .45, .5, .5, .3]),
         ("Light Brown Crunchy.nam", [], [])]
ports = lambda controls, resizable: {**{f"control_{i}": None for i in range(1, 9)}, **{f"control_{i}": c for i, c in enumerate(controls, 1)}, **({} if resizable else {"quality_scale": None})}
cases = [(cases[1][0], ports(cases[1][1], True), cases[1][2]), ("Mesa Mark IIC+ Lead, V30 cab, Treble 7, Presence 6, bright on.pnam", ports(cases[0][1], False), cases[0][2])]
html = f"""<!doctype html><meta charset=utf8><link rel=stylesheet href="{(M/'css/main.css').as_uri()}"><link rel=stylesheet href="{(M/'css/pedals.css').as_uri()}"><style>{css}
body{{background:#3a3a3a!important;margin:0;overflow:hidden}} .slot{{position:absolute;left:40px}}</style>
<script src="{(M/'js/lib/jquery-1.9.1.min.js').as_uri()}"></script><script src="{(M/'js/lib/mustache.js').as_uri()}"></script><body><script>
var tpl={json.dumps((D/'icon.html').read_text())}, js=eval('('+{json.dumps((D/'script.js').read_text())}+')'), cases={json.dumps(cases)}
cases.forEach(function(c,n){{
 var icon=$('<div class="slot mod-pedal">').css('top',30+n*430).html(Mustache.render(tpl,{{controls:[{{name:'Input Lvl',symbol:'input_level'}},{{name:'Output Lvl',symbol:'output_level'}}],effect:{{parameters:[{{path:true,uri:'m',files:[]}}],ports:{{audio:{{input:[],output:[]}}}}}}}})).appendTo('body')
 icon.find('.nam-model-size').addClass(n?'off':'on')
 icon.find('.mod-enumerated-selected').text(c[0]); icon.find('.mod-footswitch').addClass('off')
 icon.find('.mod-knob-image').css('background-position',-25*100+'px 0')
 var data={{}}, ev=function(e){{e.data=data;e.icon=icon;e.settings=$('<div>');js(e)}}
 ev({{type:'start',ports:[],parameters:[]}})
 ev({{type:'change',uri:'x#portDescriptions',value:JSON.stringify(c[1])}})
 c[2].forEach(function(v,i){{ev({{type:'change',symbol:'control_'+(i+1),value:v}});icon.find('[mod-port-symbol=control_'+(i+1)+']').css('background-position',-Math.round(v*49)*56+'px 0')}})
}})</script>"""
(O/"t.html").write_text(html)
bg = []
if "--screenshots" in sys.argv:  # transparent, for the plugin's own screenshot and thumbnail
    bg = ["--default-background-color=00000000"]; (O/"t.html").write_text(html.replace("background:#3a3a3a!important", "background:transparent!important").replace("<!doctype html>", "<!doctype html><style>html{background:transparent!important}</style>"))
subprocess.run(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", *bg, "--force-device-scale-factor=2", f"--user-data-dir={O}/chrome", "--window-size=640,880", f"--screenshot={O}/shot.png", (O/"t.html").as_uri()], timeout=45, capture_output=True)
if bg:
    from PIL import Image
    im = Image.open(O/"shot.png").convert("RGBA").crop((80, 60, 1200, 852))
    im.resize((560, 396), Image.LANCZOS).save(D/"screenshot.png"); im.resize((91, 64), Image.LANCZOS).save(D/"thumbnail.png")
