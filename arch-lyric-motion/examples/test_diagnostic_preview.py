#!/usr/bin/env python3
"""Neutral silent fixture: diagnostic flag is narrow, labeled, and never final."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent.parent
PY=sys.executable
def run(args,check=False):
 r=subprocess.run([PY,*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 if check and r.returncode:raise RuntimeError(r.stdout)
 return r
with tempfile.TemporaryDirectory() as td:
 d=Path(td);run([root/'examples/make_fixture.py',d],True)
 cfg=json.loads((d/'fixture.json').read_text())
 evidence={'status':'review_required','audio_sha256':hashlib.sha256((d/'silent.wav').read_bytes()).hexdigest(),'duration':8.4,'warnings':['synthetic diagnostic test only']}
 def write(name,config):
  f=d/name;f.write_text(json.dumps(config));return f
 reviewed=write('candidate.json',dict(cfg,alignmentReport=evidence,alignmentMode='manual_confirmed'))
 prepare=root/'scripts/prepare.py'
 def attempt(conf,*opts):return run([prepare,conf,'--out',d/'rejected',*opts])
 assert attempt(reviewed).returncode and not (d/'rejected').exists()
 assert attempt(d/'fixture.json','--alignment',reviewed).returncode and not (d/'rejected').exists()
 for status in ('draft','error','manual_confirmed','auto_candidate'):
  bad=write(status+'.json',dict(cfg,alignmentReport=dict(evidence,status=status)))
  assert attempt(bad,'--diagnostic-preview').returncode and not (d/'rejected').exists()
 for bad in (dict(evidence,audio_sha256='wrong'),dict(evidence,duration=100),{'status':'review_required','duration':8.4},dict(evidence,duration=None)):
  conf=write('bad.json',dict(cfg,alignmentReport=bad))
  assert attempt(conf,'--diagnostic-preview').returncode and not (d/'rejected').exists()
 print('PASS: 10 invalid/default diagnostic entry paths rejected',flush=True)
 project=d/'review';res=run([prepare,d/'fixture.json','--alignment',reviewed,'--out',project,'--diagnostic-preview'],True)
 print(res.stdout,flush=True)
 meta=json.loads((project/'project.json').read_text());assert meta['diagnostic_only'] and meta['alignmentMode']=='review_required'
 for extra in ([],['--reviewed-sync']):
  res=run([project/'render.py',project,*extra]);assert res.returncode and 'full export is prohibited' in res.stdout,res.stdout
 print('PASS: full export refused even with --reviewed-sync',flush=True)
 res=run([project/'render.py',project,'--preview',0,2.4,'--width',240,'--height',426,'--fps',30,'--jobs',1],True)
 print(res.stdout,flush=True)
 video=project/'signal-garden_sync-review.mp4'
 res=run([project/'qa.py',project,video],True)
 report=json.loads((project/'qa/report.json').read_text())
 assert report['diagnostic_only'] and report['watermark']['review_label_pass'] and report['watermark']['static_screen_position_pass']
 print('PASS: actual decoded preview has static logo and SYNC REVIEW label, exact audio/cues/orbit',flush=True)
