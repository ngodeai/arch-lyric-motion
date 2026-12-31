#!/usr/bin/env python3
"""Integration negative tests. Silent neutral fixture only; no remote calls."""
import json, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parent.parent
pre=root/'scripts'/'prepare.py'
with tempfile.TemporaryDirectory() as d:
 d=Path(d);subprocess.run([sys.executable,str(root/'examples'/'make_fixture.py'),str(d)],check=True,stdout=subprocess.DEVNULL)
 cfg=json.loads((d/'fixture.json').read_text())
 def call(args):return subprocess.run([sys.executable,str(pre),*map(str,args)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 for status in ('review_required','error','draft'):
  bad=dict(cfg,alignmentReport={'status':status},alignmentMode='manual_confirmed')
  q=d/(status+'.json');q.write_text(json.dumps(bad))
  r=call([q,'--out',d/'direct']);assert r.returncode and not (d/'direct').exists(),r.stdout
  r=call([d/'fixture.json','--alignment',q,'--out',d/'merged']);assert r.returncode and not (d/'merged').exists(),r.stdout
 print('PASS: 6 direct/merged alignment status bypass negatives')
 wrong=dict(cfg,alignmentReport={'status':'manual_confirmed','audio_sha256':'not-source'})
 q=d/'wrong.json';q.write_text(json.dumps(wrong));r=call([q,'--out',d/'wrong']);assert r.returncode and 'different audio' in r.stdout
 print('PASS: mismatched audio hash is rejected')
