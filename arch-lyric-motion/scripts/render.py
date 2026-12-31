#!/usr/bin/env python3
"""Render full or preview portrait video; reuse only matching, verified chunk cache."""
import argparse, concurrent.futures, hashlib, json, math, os, subprocess, sys
from pathlib import Path
from watermark import metadata as watermark_metadata
def probe(path):
 try:return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)],stderr=subprocess.DEVNULL))
 except Exception:return None
def verify(path,frames,w,h,fps):
 j=probe(path)
 if not j:return False
 v=next((s for s in j['streams'] if s['codec_type']=='video'),None)
 return bool(v and int(v.get('nb_frames',-1))==frames and v.get('width')==w and v.get('height')==h and v.get('r_frame_rate')==f'{fps}/1' and v.get('codec_name')=='h264')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('project',nargs='?',default='.',type=Path)
 p.add_argument('--reviewed-sync',action='store_true',help='Assert actual listening/confirmed phonetic preview review before full render');p.add_argument('--preview',nargs=2,type=float,metavar=('START','END'));p.add_argument('--out',type=Path);p.add_argument('--width',type=int,default=480);p.add_argument('--height',type=int,default=854);p.add_argument('--fps',type=int,default=60);p.add_argument('--chunk-seconds',type=float,default=4.4);p.add_argument('--jobs',type=int,default=1);p.add_argument('--crf',type=int,default=17)
 a=p.parse_args();root=a.project.resolve();meta=json.loads((root/'project.json').read_text());dur=meta['duration'];fps=a.fps
 timeline_meta=json.loads((root/'assets/arch-timeline.json').read_text())['meta']
 if timeline_meta!=meta:sys.exit('Project/timeline metadata mismatch; prepare a new project from the reviewed config.')
 src=json.loads((root/'source-cues.json').read_text())
 if bool(src.get('diagnostic_only'))!=bool(meta.get('diagnostic_only')) or src.get('alignmentMode')!=meta.get('alignmentMode'):sys.exit('Source-cue review status mismatch; prepare a new project.')
 camera_qa=json.loads((root/'QA_camera.json').read_text())
 if camera_qa['timeline_sha256']!=hashlib.sha256((root/'assets/arch-timeline.json').read_bytes()).hexdigest():sys.exit('Camera timeline hash is stale; reprepare with reviewed cues.')
 status=meta.get('alignmentReport',{}).get('status')
 diagnostic=bool(meta.get('diagnostic_only'))
 if diagnostic or status=='review_required':
  if not diagnostic or status!='review_required':sys.exit('Project diagnostic status mismatch; reprepare.')
  if not a.preview:sys.exit('SYNC REVIEW project: full export is prohibited, even with --reviewed-sync. Prepare a NEW project after genuine alignment review.')
 elif status and status not in ('auto_candidate','manual_confirmed'):sys.exit('Unreviewed or error alignment cannot be rendered.')
 if watermark_metadata(root/'assets')['source_sha256']!=meta['watermark']['source_sha256']:sys.exit('Watermark source assets changed; reprepare.')
 if not a.preview and not a.reviewed_sync and meta['alignmentMode'] not in ['manual_confirmed','synthetic-silent-fixture']:sys.exit('Full export requires --reviewed-sync after listening/confirmed alignment review. Render --preview first.')
 if fps not in [24,30,60,120] or 120%fps:sys.exit('fps must divide 120: 24, 30, 60 or 120')
 if a.width<128 or a.height<228 or a.width%2 or a.height%2 or abs(a.width/a.height-480/854)>.015:sys.exit('Use even portrait dimensions, near 9:16')
 if a.jobs<1 or a.jobs>12 or not .5<=a.chunk_seconds<=10 or not 12<=a.crf<=28:sys.exit('Invalid jobs, chunk seconds or CRF')
 n=math.ceil(dur*fps-1e-7);start,end=0,n
 if a.preview:
  if not 0<=a.preview[0]<a.preview[1]<=dur+1/fps:sys.exit('Preview outside source audio interval')
  start=round(a.preview[0]*fps);end=min(n,round(a.preview[1]*fps))
 if end<=start:sys.exit('Preview has no frames')
 mode='sync-review' if diagnostic else ('preview' if a.preview else 'final');out=(a.out.resolve() if a.out else root/f'{meta["slug"]}_{mode}.mp4')
 out.parent.mkdir(parents=True,exist_ok=True)
 # Content-addressed cache covers all source bytes, scripts, font assets, audio,
 # camera, and encoding configuration. Invalid/truncated part files are never reused.
 hash_=hashlib.sha256()
 for f in sorted([*root.glob('*.js'),*root.glob('*.mjs'),*root.glob('*.py'),root/'project.json',root/'camera.json',*root.glob('assets/*')]):
  if f.is_file():hash_.update(str(f.relative_to(root)).encode());hash_.update(f.read_bytes())
 hash_.update(f'{a.width}:{a.height}:{fps}:{a.crf}'.encode())
 cache=root/'chunks'/hash_.hexdigest()[:18];cache.mkdir(parents=True,exist_ok=True)
 step=round(a.chunk_seconds*fps);pieces=[(i,min(step,end-i)) for i in range(start,end,step)]
 def task(item):
  i,count=item;dest=cache/f'f{i:08d}_{count}.mp4';temp=dest.with_suffix('.part.mp4')
  if verify(dest,count,a.width,a.height,fps):print(f'Reuse {dest.name}',flush=True);return dest
  env=dict(os.environ,START_FRAME=str(i),FRAME_COUNT=str(count),FPS=str(fps),WIDTH=str(a.width),HEIGHT=str(a.height),CRF=str(a.crf),OUT=str(temp),OPENBLAS_NUM_THREADS='1')
  with open(dest.with_suffix('.log'),'w') as log:
   subprocess.run([sys.executable,'-u','native-render.py'],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  if not verify(temp,count,a.width,a.height,fps):raise RuntimeError(f'Incomplete chunk {temp}')
  temp.replace(dest);print(f'Completed {dest.name}',flush=True);return dest
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex:parts=list(ex.map(task,pieces))
 spec=cache/f'concat_{start}_{end}.txt';spec.write_text(''.join(f"file '{q.name}'\n" for q in parts))
 audio=root/meta['audio_path']
 if hashlib.sha256(audio.read_bytes()).hexdigest()!=meta['source_audio_sha256']:raise RuntimeError('Source audio changed; reprepare new project')
 temp=out.with_suffix('.part.mp4')
 subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','concat','-safe','0','-i',str(spec),'-ss',str(start/fps),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-t',str((end-start)/fps),'-movflags','+faststart',str(temp)],check=True)
 if not verify(temp,end-start,a.width,a.height,fps):raise RuntimeError('Final mux frame count mismatch')
 subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(temp),'-f','null','-'],check=True)
 temp.replace(out)
 print(json.dumps({'video':str(out),'frames':end-start,'fps':fps,'start':start/fps,'end':end/fps,'cache':str(cache),'diagnostic_only':diagnostic,'alignment_status':status},indent=2))
if __name__=='__main__':main()
