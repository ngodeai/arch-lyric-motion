#!/usr/bin/env python3
"""Neutral, silent palette regression; verifies appearance changes only."""
import argparse,json,subprocess,sys,hashlib
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true');a=p.parse_args()
d=a.out.resolve();d.mkdir(parents=True,exist_ok=True)
def run(*args):subprocess.run([sys.executable,*map(str,args)],check=True)
run(root/'examples/make_fixture.py',d)
cfg=json.loads((d/'fixture.json').read_text())
assert 'palette' not in cfg
pink=dict(cfg,palette='original-pink');(d/'pink.json').write_text(json.dumps(pink))
bad=dict(cfg,palette='unrecognized-palette');(d/'bad.json').write_text(json.dumps(bad))
r=subprocess.run([sys.executable,str(root/'scripts/prepare.py'),str(d/'bad.json'),'--out',str(d/'rejected')],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
assert r.returncode and 'palette must be' in r.stdout and not (d/'rejected').exists()
blue,rose=d/'blue-project',d/'pink-project'
run(root/'scripts/prepare.py',d/'fixture.json','--out',blue)
run(root/'scripts/prepare.py',d/'pink.json','--out',rose)
load=lambda q:json.loads(q.read_text())
b,p=load(blue/'project.json'),load(rose/'project.json')
assert b['palette']=='electric-blue' and p['palette']=='original-pink'
assert load(blue/'source-cues.json')['palette']==b['palette']
assert load(rose/'source-cues.json')['palette']==p['palette']
B,P=load(blue/'assets/arch-timeline.json'),load(rose/'assets/arch-timeline.json')
for key in ['glyphRows','cuts','transition_halfwidth','uiEvents','spectrum','duration']:
 assert B[key]==P[key],f'Palette changed {key}'
for f in ['camera.json','camera-base.json','caret-120hz.json','assets/audio_features.json','assets/ngodeai-icon.png','assets/ngodeai-wordmark.png']:
 assert (blue/f).read_bytes()==(rose/f).read_bytes(),f'Palette changed invariant asset {f}'
assert (blue/b['audio_path']).read_bytes()==(rose/p['audio_path']).read_bytes()
x=Image.open(blue/'assets/desktop1.png').convert('RGB').getpixel((10,10));y=Image.open(rose/'assets/desktop1.png').convert('RGB').getpixel((10,10))
assert x[2]>x[0]+40 and y[0]>y[2]+20,(x,y)
assert (blue/'assets/desktop1.png').read_bytes()!=(rose/'assets/desktop1.png').read_bytes()
print('PASS: default Electric Blue, original-pink override, palette-only invariants, invalid palette gate',flush=True)
if a.render:
 run(blue/'render.py',blue,'--preview',2.4,4.4,'--width',240,'--height',426,'--fps',30,'--chunk-seconds',2,'--jobs',1)
 run(blue/'qa.py',blue,blue/'signal-garden_preview.mp4','--start',2.4)
 report=load(blue/'qa/report.json');assert report['palette']=='electric-blue' and report['decode_pass'] and report['watermark']['static_screen_position_pass']
 print('PASS: actual decoded neutral default-blue preview, original audio, logo, exact cue/orbit invariants',flush=True)
