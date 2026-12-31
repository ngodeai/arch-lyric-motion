#!/usr/bin/env python3
"""Generate only a SILENT, synthetic eight-second test fixture. Never user delivery."""
import argparse, json, wave
from pathlib import Path
a=argparse.ArgumentParser(description=__doc__);a.add_argument('out',type=Path);p=a.parse_args().out
p.mkdir(parents=True,exist_ok=True)
dur=8.4
with wave.open(str(p/'silent.wav'),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(int(dur*16000)*2))
rows=[['Neon','rises'],['Quiet','screens','glow'],['Letters','drift'],['Motion','follows'],['each','word']]
# Explicit fabricated test cues, no claim that silence contains vocals.
timing=[(.30,.99),(1.05,1.75),(1.98,2.40),(2.45,2.94),(2.99,3.40),(3.65,4.30),(4.35,4.91),(5.05,5.62),(5.65,6.47),(6.80,7.21),(7.24,7.80)]
words=[dict(text=t,start=s,end=e,syllables=[dict(text=t,start=s,end=e)]) for t,(s,e) in zip([w for r in rows for w in r],timing)]
(p/'fixture.json').write_text(json.dumps(dict(title='Signal Garden',subtitle='Silent motion QA',audio='silent.wav',lyrics=[' '.join(r) for r in rows],words=words,alignmentMode='synthetic-silent-fixture',cuts=[2.0,4.65,6.75]),indent=2))
print(p/'fixture.json')
