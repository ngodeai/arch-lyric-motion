#!/usr/bin/env python3
"""Compile a NEW local-audio project from explicit, checked text and acoustic cues."""
import os, argparse, hashlib, json, math, re, shutil, subprocess, sys, tempfile, unicodedata
from pathlib import Path
import numpy as np
import regex

ROOT=Path(__file__).resolve().parent.parent
SCRIPTS=ROOT/'scripts'
FILES=['arch-shell.js','interactions.js','native-shell.mjs','native-render.py','export-caret.mjs','desktop_assets.py','camera.py','render.py','qa.py','watermark.py','package.json','requirements.txt']
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def gs(s):return regex.findall(r'\X',s)
def fail(s):raise ValueError(s)
def num(n,where):
 if isinstance(n,bool) or not isinstance(n,(int,float)) or not math.isfinite(n):fail(f'{where}: expected finite numeric seconds')
 return float(n)
def clean(s):return ' '.join(s.split())
def validated_words(config,duration,diagnostic_preview=False):
 rows=config.get('lyrics')
 if isinstance(rows,str):rows=rows.splitlines()
 if not isinstance(rows,list) or not rows or any(not isinstance(s,str) or not clean(s) for s in rows):fail('lyrics must be nonempty explicit rows (strings)')
 rows=[clean(s) for s in rows]
 words=config.get('words')
 if not isinstance(words,list) or not words:fail('No timed words. First align local audio and exact user-supplied text, then inspect timing; do not invent timings.')
 supplied=' '.join(rows).split()
 if [w.get('text') for w in words]!=supplied:fail('Timed words differ from the exact lyrics. Correct cues or explicit excerpt; do not invent or silently omit lyrics.')
 status=config.get('alignmentReport',{}).get('status')
 if diagnostic_preview:
  if status!='review_required':fail('Diagnostic preview requires a review_required alignment report')
 elif config.get('alignmentMode') in ['unverified','low-confidence','review_required','error','draft'] or (config.get('alignmentReport') and status not in ['auto_candidate','manual_confirmed']):fail('Alignment is unverified. Correct/verify it before prepare.')
 previous=-1
 W=[]
 for i,w in enumerate(words):
  text=w['text'];letters=gs(text); n=len(letters);start=num(w.get('start'),f'word {i} start');end=num(w.get('end'),f'word {i} end')
  if start<0 or end<=start or end>duration+.015:fail(f'word {i}: times must lie within source duration with positive interval')
  if start<previous-.015:fail(f'word {i}: overlapping/reversed words; verify audio cues')
  previous=end
  sy=w.get('syllables')
  if not sy:sy=[{'text':text,'start':start,'end':end}]
  if ''.join(s['text'] for s in sy)!=text:fail(f'word {i}: syllables must concatenate EXACTLY to word')
  raw=w.get('glyphOnsets')
  if raw is not None:
   if len(raw)!=n:fail(f'word {i}: glyphOnsets count must match Unicode graphemes ({n})')
   raw=[num(v,f'word {i} glyphOnsets') for v in raw]
   if any(v<start-.035 or v>end+.015 for v in raw) or any(x>y for x,y in zip(raw,raw[1:])):fail(f'word {i}: invalid/reversed acoustic glyph anchors')
  starts=[];ends=[];ss=[];si=[];fade=[];prev=start
  for j,s in enumerate(sy):
   st=num(s['start'],'syllable start');en=num(s['end'],'syllable end');cnt=len(gs(s['text']))
   if not cnt or st<start-.015 or en>end+.015 or en<=st or st<prev-.015:fail(f'word {i} syllable {j}: overlapping or out-of-word boundary')
   prev=en;ss.append([s['text'],st,en])
   d=max(.01,en-st);uniform=np.linspace(st,st+d*.82,cnt) if cnt>1 else np.array([st])
   if raw is None:reveals=uniform.copy()
   else:
    acoustic=np.asarray(raw[len(starts):len(starts)+cnt]);reveals=.55*np.clip(acoustic,st,en)+.45*uniform;reveals[0]=st
   # Consonant bursts shouldn't pop an entire word at once. Keep inside the
   # actual syllable, enforce monotonic local spacing without shifting next cue.
   lo=st;hi=max(lo,en-min(.035,d*.11));gap=min(.033,max(.001,(hi-lo)/max(2,cnt*1.6)))
   for k in range(cnt):reveals[k]=np.clip(reveals[k],lo+k*gap,hi-(cnt-1-k)*gap)
   for k in range(1,cnt):reveals[k]=max(reveals[k],reveals[k-1]+gap)
   starts.extend(map(float,reveals));si.extend([j]*cnt)
   fade.extend([float(np.clip(d*.22/max(1,cnt*.55),.035,.110))]*cnt)
  if any(x>y for x,y in zip(starts,starts[1:])):fail(f'word {i}: nonmonotonic glyphs; verify syllables')
  W.append(dict(word=text,graphemes=letters,start=start,end=end,raw_onset=raw or starts.copy(),reveal=starts,fade=fade,syllables=ss,syllableIndex=si,sustain=end))
 # Preserve provided row boundaries; wrap long rows at word boundaries to
 # keep code and player typography readable. The exact token sequence stays.
 limit=int(config.get('maxRowGraphemes',23))
 if not 12<=limit<=36:fail('maxRowGraphemes must be 12-36')
 out=[];i=0
 for row in rows:
  active=[];length=0
  for token in row.split():
   w=W[i];i+=1;cnt=len(gs(token))
   if active and length+1+cnt>limit:
    out.append(active);active=[];length=0
   active.append(w);length+=cnt+(len(active)>1)
  if active:out.append(active)
 result=[dict(start=r[0]['start'],end=r[-1]['end'],text=' '.join(w['word'] for w in r),words=r) for r in out]
 return rows,result
def duration_and_features(audio):
 # Use the decoded source interval, not container duration including MP3 encoder delay.
 p=subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(audio),'-map','0:a:0','-ac','1','-ar','16000','-f','f32le','-'],check=True,stdout=subprocess.PIPE)
 samples=np.frombuffer(p.stdout,'<f4')
 if len(samples)<16000*3:fail('This four-workspace preset needs at least 3 seconds of local audio.')
 dur=len(samples)/16000;n=math.ceil(dur*60)+1
 pad=np.pad(samples,(512,1200));hz=np.geomspace(40,7500,39)
 lo=np.maximum(1,(hz[:-1]*1024/16000).astype(int));hi=np.maximum(lo+1,(hz[1:]*1024/16000).astype(int));arr=[]
 for k in range(0,n,160):
  off=np.minimum(len(samples),(np.arange(k,min(k+160,n))*16000/60).astype(int));sp=np.abs(np.fft.rfft(pad[off[:,None]+np.arange(1024)]*np.hanning(1024)))**2
  cs=np.pad(np.cumsum(sp,axis=1),((0,0),(1,0)));arr.extend(np.log1p(np.sqrt(np.maximum(0,(cs[:,hi]-cs[:,lo])/(hi-lo)))))
 bands=np.asarray(arr);bands=np.clip(bands/np.maximum(.02,np.percentile(bands,96,axis=0)),0,1)
 for i in range(1,len(bands)):bands[i]=np.maximum(bands[i],bands[i-1]*.86)
 bass=bands[:,:6].mean(axis=1);kick=np.clip(bass-np.r_[bass[0],bass[:-1]]*.73,0,1)
 ts=np.arange(math.ceil(dur*120)+2)/120
 env=dict(kick_120hz=np.interp(ts,np.arange(n)/60,kick).round(5).tolist(),bass=np.interp(ts,np.arange(n)/60,bass).round(5).tolist())
 return dur,bands.round(4).tolist(),env
def scene_schedule(cfg,rows,dur):
 cuts=cfg.get('cuts')
 if cuts is not None:
  if len(cuts)!=3:fail('cuts: three interior workspace times, seconds, increasing')
  cuts=[0]+[num(v,'cut') for v in cuts]+[dur]
 else:
  # Prefer actual row entrances close to the V7 story rhythm; preserve
  # minimum scene durations and leave enough transition overlap.
  cuts=[0]
  minscene=min(.85,dur*.18)
  for j,f in enumerate([.365,.595,.905]):
   low=cuts[-1]+minscene;high=dur-(3-j)*minscene;ideal=float(np.clip(f*dur,low,high))
   candidates=[r['start'] for r in rows if low<=r['start']<=high and abs(r['start']-ideal)<min(1.4,dur*.065)]
   cut=min(candidates,key=lambda t:abs(t-ideal)) if candidates else ideal
   cuts.append(float(cut))
  cuts.append(dur)
 if not all(b-a>=min(.65,dur*.15) for a,b in zip(cuts,cuts[1:])):fail('Workspace cuts leave too little room or are not increasing.')
 h=[0]+[float(min(v,(cuts[i]-cuts[i-1])*.20,(cuts[i+1]-cuts[i])*.20)) for i,v in enumerate([.60,.66,.44],1)]
 return cuts,h
def schedule(rows,cuts):
 def ev(scene,center,length,kind='center'):
  a,b=cuts[scene:scene+2];dur=b-a;length=min(length,dur*.65);center=a+dur*center
  left=float(np.clip(center-length/2,a,b-length));right=left+length
  return dict(start=left,end=right,click=left+length*.60,accept=left+length*.65,moveAt=left+length*.35)
 E={'focus':ev(0,.09,.90),'terminalCompletion':ev(0,.40,1.25),'cueBadge':ev(0,.91,.85),
 'launch0':ev(0,.945,.85),'launch1':ev(1,.91,1.0),'tooltip':ev(2,.17,1.15),
 'editorCompletion':ev(2,.39,1.62),'diagnostic':ev(2,.57,.80),'launch2':ev(2,.94,.85)}
 def selected(scene):
  a,b=cuts[scene:scene+2];limit=b-(.65 if scene==2 else .02);choices=[(i,r) for i,r in enumerate(rows) if a+.12<r['end']<limit-.26]
  if not choices:return None
  i,r=choices[-1];st=r['end']+.035;en=min(limit,st+.75)
  return dict(start=st,end=en,row=i)
 E['selection']=selected(2);E['finalSelection']=selected(3)
 return E
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('config',type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--alignment',type=Path,help='Timed alignment JSON {lyrics,words}, checked against config')
 p.add_argument('--diagnostic-preview',action='store_true',help='Allow hash-bound structural review_required candidate only; visibly labeled SYNC REVIEW and preview exports only')
 args=p.parse_args();cfg=load(args.config)
 if args.alignment:
  al=load(args.alignment);cfg['words']=al.get('words');cfg['alignmentReport']=al.get('alignmentReport',{});cfg['alignmentMode']=cfg['alignmentReport'].get('status',al.get('alignmentMode',cfg.get('alignmentMode','user-cues')))
  if al.get('lyrics') is not None and ' '.join(al['lyrics'] if isinstance(al['lyrics'],list) else al['lyrics'].splitlines()).split()!=' '.join(cfg['lyrics'] if isinstance(cfg['lyrics'],list) else cfg['lyrics'].splitlines()).split():fail('Aligned text differs from config lyrics')
 # Security: explicitly authorized local file only, never URL/download.
 source=(args.config.resolve().parent/Path(cfg['audio'])).resolve()
 if not source.is_file():fail('audio must be an existing authorized local audio file')
 report=cfg.get('alignmentReport',{})
 if args.diagnostic_preview:
  if report.get('status')!='review_required':fail('--diagnostic-preview requires review_required alignmentReport, not draft/error or a confirmed report')
  if report.get('diagnosticPreviewAllowed') is False:fail('Alignment evidence explicitly does not support a diagnostic lyric preview; correct candidate first.')
  if not report.get('audio_sha256') or not report.get('duration'):fail('Diagnostic candidate requires original audio SHA256 and duration evidence')
  if report['audio_sha256']!=sha(source):fail('Diagnostic candidate audio hash does not match source.')
 if report:
  if report.get('status') not in ('auto_candidate','manual_confirmed') and not (args.diagnostic_preview and report.get('status')=='review_required'):fail('Alignment status requires review; do not prepare until corrected (or explicit diagnostic-only preview).')
  cfg['alignmentMode']=report['status'] # report is authoritative, never allow a caller-supplied alias to bypass review
  if report.get('audio_sha256') and report['audio_sha256']!=sha(source):fail('Alignment was made against a different audio file.')
 if args.alignment and al.get('audio') and not report.get('audio_sha256'):
  aligned_audio=(args.alignment.resolve().parent/Path(al['audio'])).resolve()
  if not aligned_audio.is_file() or sha(aligned_audio)!=sha(source):fail('Cannot verify aligned audio matches selected source; rerun alignment locally.')

 palette=cfg.get('palette','electric-blue')
 if palette not in ('electric-blue','original-pink'):fail('palette must be electric-blue (default) or original-pink')
 title=clean(str(cfg.get('title','')))
 if not title:fail('Track title required')
 subtitle=clean(str(cfg.get('subtitle','Local audio')))
 slug=re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',title.lower()).encode('ascii','ignore').decode()).strip('-')[:48] or 'local-audio'
 id_='track_'+re.sub(r'[^a-z0-9_]','_',slug)[:22]
 dur,spectrum,env=duration_and_features(source)
 if report.get('duration') is not None and abs(num(report['duration'],'alignment duration')-dur)>.035:fail('Alignment duration differs from source audio.')
 lyrics,rows=validated_words(cfg,dur,args.diagnostic_preview);cuts,h=scene_schedule(cfg,rows,dur)
 out=args.out.resolve()
 if out.exists():fail(f'Output {out} exists. Choose a new folder; render.py resumes existing projects without reprepare.')
 out.parent.mkdir(parents=True,exist_ok=True)
 tmp=Path(tempfile.mkdtemp(prefix=out.name+'.tmp-',dir=out.parent))
 try:
  asset=tmp/'assets';asset.mkdir()
  for f in (ROOT/'assets').iterdir():
   if f.is_file():shutil.copy2(f,asset/f.name)
  for f in FILES:shutil.copy2(SCRIPTS/f,tmp/f)
  aud=asset/('source_audio'+source.suffix.lower());shutil.copy2(source,aud)
  mode=cfg.get('alignmentMode') or cfg.get('alignmentReport',{}).get('status') or ('manual-word' if any(not w.get('syllables') and w.get('glyphOnsets') is None for w in cfg['words']) else 'user-cues');meta=dict(title=title,subtitle=subtitle,palette=palette,slug=slug,identifier=id_,duration=dur,audio_path=str(aud.relative_to(tmp)),source_audio_sha256=sha(aud),bpm=cfg.get('bpm'),alignmentMode=mode,alignmentReport=cfg.get('alignmentReport',{}),diagnostic_only=bool(args.diagnostic_preview))
  if meta['bpm'] is not None and not 20<=num(meta['bpm'],'bpm')<=400:fail('BPM outside plausible 20–400; omit unknown BPM')
  from watermark import metadata as watermark_metadata
  meta['watermark']=watermark_metadata(asset)
  write(tmp/'project.json',meta);write(tmp/'source-cues.json',dict(title=title,subtitle=subtitle,palette=palette,audio=meta['audio_path'],lyrics=lyrics,words=cfg['words'],cuts=cuts[1:4],alignmentMode=meta['alignmentMode'],diagnostic_only=meta['diagnostic_only'],alignmentReport=meta['alignmentReport']))
  timeline=dict(glyphRows=rows,cuts=cuts,transition_halfwidth=h,spectrum=spectrum,uiEvents=schedule(rows,cuts),duration=dur,meta=meta)
  write(asset/'arch-timeline.json',timeline);write(asset/'audio_features.json',env)
  subprocess.run([sys.executable,'desktop_assets.py'],cwd=tmp,check=True)
  env=dict(os.environ);env['NODE_PATH']=str(SCRIPTS/'node_modules')+os.pathsep+env.get('NODE_PATH','');subprocess.run([sys.executable,'camera.py'],cwd=tmp,env=env,check=True)
  tmp.rename(out)
 except Exception:
  shutil.rmtree(tmp,ignore_errors=True);raise
 print(json.dumps({'project':str(out),'duration':dur,'rows':len(rows),'glyphs':sum(len(w['reveal']) for r in rows for w in r['words']),'mode':meta['alignmentMode'],'diagnostic_only':meta['diagnostic_only'],'cuts':cuts},indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,KeyError,TypeError,subprocess.CalledProcessError) as e:sys.exit(f'prepare: {e}')
