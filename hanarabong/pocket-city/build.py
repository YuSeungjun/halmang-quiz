"""Assemble the skill's offline drawing and interaction engine with the Korean viewer."""
import argparse
import base64
import html
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
PLACES = HERE / 'places'
parser = argparse.ArgumentParser()
parser.add_argument('--skill', type=Path, default=Path.home() / '.codex/skills/pocket-city')
parser.add_argument('--place', choices=sorted(p.parent.name for p in PLACES.glob('*/city.json')), default='iho')
args = parser.parse_args()
skill = args.skill
WORK = PLACES / args.place
out = HERE.parent / f'public/assets/{args.place}-pocket-city.html'

with tempfile.TemporaryDirectory() as tmp:
    assembled = Path(tmp) / 'scene.html'
    scene = json.loads((WORK / 'scene.json').read_text())
    city = json.loads((WORK / 'city.json').read_text())
    scene['lawns'].extend(city.get('gardens', []))
    for path in city.get('promenades', []):
        scene['routes'].extend({'kind':'ped','p':points} for points in (path, path[::-1]))
    scene_file = Path(tmp) / 'scene.json'
    scene_file.write_text(json.dumps(scene, ensure_ascii=False))
    landmarks = WORK / 'landmarks.js'
    terrain = WORK / 'terrain.json'
    if terrain.exists():
        combined = Path(tmp) / 'landmarks.js'
        shared = HERE / 'relief.js'
        overview_file = WORK / 'overview.json'
        wide = ('const HEADLAND=' + overview_file.read_text() + ';\n') if overview_file.exists() else ''
        extension = (HERE / 'west.js').read_text() if args.place in ('handam', 'hyeopjae', 'hallim') else ''
        combined.write_text('const RELIEF=' + terrain.read_text() + ';\n' + wide +
                            shared.read_text() + '\n' + extension + '\n' + landmarks.read_text())
        landmarks = combined
    elif args.place in ('gwandeok', 'seongeup'):
        combined = Path(tmp) / 'landmarks.js'
        shared = HERE / 'hanok.js'
        combined.write_text(shared.read_text() + '\n' + landmarks.read_text())
        landmarks = combined
    subprocess.run([sys.executable, skill / 'scripts/build.py', '--scene', scene_file,
                    '--city', WORK / 'city.json', '--landmarks', landmarks,
                    '--out', assembled], check=True)
    original = assembled.read_text()

# One renderer factory serves the worker and the main-thread fallback without eval.
engine = '\n'.join(re.findall(r'<script type="text/plain" id="[^"]+">(.*?)</script>', original, re.S))
if terrain.exists():
    flat_scene = 'paintOps(g,compileInk(scene(m.time)));'
    if engine.count(flat_scene) != 1:
        raise ValueError('Pocket City painter changed: terrain drawing entry point missing')
    engine = engine.replace(flat_scene, 'paintRelief(g,m.time,m.camera);')
if city.get('eyeView'):
    engine = engine.replace('Math.min(78, pitch)', 'Math.min(90, pitch)')
factory = 'function createPocketRenderer(phoneProfile) {\nself.PHONE_PROFILE=phoneProfile;\nself.PAGE_SEARCH="";\n'
factory += engine + '\nreturn renderFrame;\n}\n'
blocks = original[original.index('<script type="application/json" id="cityData">'):original.rindex('<script>')]
controller = (skill / 'assets/page.js').read_text()
# Use our landscape picker in place of the kit's calendar and weather controls.
start_seasons = controller.index('const SEASONS=')
end_seasons = controller.index('const wobble=', start_seasons)
landscapes = (HERE / 'landscapes.js').read_text()
controller = controller[:start_seasons] + landscapes + '\n' + controller[end_seasons:]
start_notes = controller.index('const notes=(CITY.notes')
end_notes = controller.index('/* ---------- interaction', start_notes)
controller = controller[:start_notes] + controller[end_notes:]
start_handler = controller.index('function selectSeason(s){')
end_handler = controller.index("$('hint').textContent=", start_handler)
controller = controller[:start_handler] + controller[end_handler:]
overview = city.get('isoLabel', '항구 전경')
labels = {
    "document.title='Pocket City · '+(CITY.title||CITY.name);":"document.title=CITY.title||CITY.name;",
    "$('cityName').textContent=CITY.name;$('placeTab').textContent=CITY.name;":
        "document.querySelector('header').hidden = window.self !== window.top;",
    "lastChild.textContent=' '+size+' × '+size+' m';":
        "lastChild.textContent=' '+(CITY.extentLabel || (size+' × '+size+' m'));",
    'const maxZoom=iso.zoom*10': 'const maxZoom=CITY.maxZoom || iso.zoom*10',
    'function setView(name){':'function setView(name, startPlayback=true){',
    "if(name==='cine'){movie=0;setPlay(true)}":"if(name==='cine'){movie=0;if(startPlayback)setPlay(true)}",
    "if(view==='cine'){const k=(1-Math.cos(movie*.095))*.5;":
        "if(view==='cine'){const iso=overviewCamera; "
        "const k=(1-Math.cos(movie*.095))*(iso===cameras.iso ? (CITY.orbitAmount ?? .5) : .08);",
    "const engine=['projection','models','streetFigures','data','landmarks','city','foliage','painter'].map(id=>$(id).textContent).join('\\n');":
        "const engine='const renderFrame=('+createPocketRenderer.toString()+')(self.PHONE_PROFILE);';",
    "new Function(profileConfig()+engine+'\\nreturn renderFrame;')()":"createPocketRenderer(phone)",
    "$('scaleLine').style.width=frame.scale+'px';":
        "const metres=frame.scale>400?2:frame.scale>180?5:frame.scale>95?10:frame.scale<10?100:frame.scale<22?50:20; "
        "$('scaleMeters').textContent=metres+' m'; $('scaleLine').style.width=(frame.scale*metres/20)+'px';",
    'Cinematic':overview, 'Bird’s-eye':'위에서', 'Free view':'자유 시점',
    'Pause simulation':'움직임 멈추기', 'Play simulation':'움직임 재생',
    'Simulation paused':'일시 정지', 'Simulation live':'재생 중',
    "$('hint').textContent=phone?'Drag to turn · Pinch to zoom':'Drag to turn · Scroll to zoom';":'',
    "Interactive diorama of '+CITY.name+'. Use arrow keys to turn, plus and minus to zoom, and Home to reset.":
        f"'+CITY.name+' 미니어처. 방향키로 회전하고 더하기와 빼기 키로 확대·축소하세요. Home 키로 {overview} 시점에 돌아갑니다.",
    'The drawing could not start. Reload to try again.':'풍경을 열 수 없어요. 새로고침해 주세요.',
    "$('view').selectedOptions[0].text":f"($('view').selectedOptions[0]?.text || '{overview}')",
}
for source, translated in labels.items():
    if source not in controller:
        raise ValueError(f'Pocket City controller changed: {source}')
    controller = controller.replace(source, translated)
if city.get('eyeView'):
    # An on-site viewpoint has a fixed eye position. Dragging and zooming there
    # should keep the first-person projection until another preset is chosen.
    controller = controller.replace('function setView(name, startPlayback=true){', '''
let eyeLevel = false;
function setView(name, startPlayback=true){
  const wasEye = eyeLevel;
  if (name !== 'free') eyeLevel = name === CITY.eyeView;
  document.querySelector('.scale').hidden = eyeLevel;''')
    controller = controller.replace("if(name==='cine'){movie=0;", """if (eyeLevel !== wasEye) camera = {...(name === 'cine' ? overviewCamera : goal)};
  if(name==='cine'){movie=0;""")
    controller = controller.replace('camera:{...camera}', 'camera:{...camera,eyeLevel}').replace('Math.min(74,','Math.min(90,')
fonts = HERE.parents[1] / 'test/public/fonts'
viewer = (HERE / 'viewer.html').read_text().replace('{{name}}', html.escape(city['name']))


def embedded_font(path, family, text, weight):
    font = TTFont(path)
    glyphs = subset.Subsetter()
    glyphs.populate(text=text)
    glyphs.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    data = base64.b64encode(buf.getvalue()).decode('ascii')
    return (f"@font-face{{font-family:{family};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


ui_font = embedded_font(fonts / 'Pretendard-Regular.woff2', 'JejuUI',
                        viewer + controller + (WORK / 'city.json').read_text(), 400)
viewer = viewer.replace('<style>', '<style>' + ui_font)
license_text = '\n'.join(path.read_text() for path in
                         (skill / 'LICENSE', fonts / 'LICENSE.txt'))
scripts = blocks + '<script type="text/plain" id="pocket-license">' + license_text + '</script>\n'
scripts += '<script>\n' + factory + controller + '\n</script>'
out.write_text(viewer.replace('<!-- POCKET_CITY -->', scripts))
print(out)
