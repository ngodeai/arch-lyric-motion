#!/usr/bin/env python3
"""Validate source data/camera invariants, decode video and sample real output frames."""
import argparse, hashlib, json, math, subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from watermark import metadata as watermark_metadata,verify_video as verify_watermark
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def wave(path,offset=0):
 return np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(offset),'-i',str(path),'-vn','-ac','1','-ar','16000','-f','f32le','-']),np.float32)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('project',type=Path);p.add_argument('video',type=Path);p.add_argument('--start',type=float,default=0,help='Original audio offset for a preview');p.add_argument('--out',type=Path)
 a=p.parse_args();root=a.project.resolve();video=a.video.resolve();out=(a.out or root/'qa').resolve();out.mkdir(parents=True,exist_ok=True)
 m=json.loads((root/'project.json').read_text());timeline=json.loads((root/'assets/arch-timeline.json').read_text());src=json.loads((root/'source-cues.json').read_text());cam=json.loads((root/'QA_camera.json').read_text());words=[w for r in timeline['glyphRows'] for w in r['words']]
 glyphs=[t for w in words for t in w['reveal']]
 assert [w['word'] for w in words]==[w['text'] for w in src['words']]==(' '.join(src['lyrics'])).split(),'Exact source lyrics not preserved'
 assert all(len(w['reveal'])==len(w['graphemes'])==len(w['fade'])==len(w['syllableIndex']) for w in words),'Broken grapheme metadata'
 assert all(x<=y+1e-7 for x,y in zip(glyphs,glyphs[1:])),'Nonmonotonic glyph timing'
 assert h(root/m['audio_path'])==m['source_audio_sha256'],'Source audio checksum differs'
 assert cam['timeline_sha256']==h(root/'assets/arch-timeline.json'),'Camera stale vs timeline'
 assert cam['orbit_vector_error']<1e-8 and cam['roll_fov_focus_exact'],'Tracking changed orbit'
 streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(video)]))['streams']
 v=next(s for s in streams if s['codec_type']=='video');aud=next(s for s in streams if s['codec_type']=='audio')
 assert v['codec_name']=='h264' and v['pix_fmt']=='yuv420p' and aud['codec_name']=='aac'
 assert abs(float(v['start_time']))<.001 and abs(float(aud['start_time']))<.001
 fps=float(v['r_frame_rate'].split('/')[0])/float(v['r_frame_rate'].split('/')[1]);vd=float(v['duration']);frames=int(v['nb_frames'])
 assert abs(vd*fps-frames)<.15,'Unexpected video timing'
 if a.start==0 and abs(vd-m['duration'])<=1/fps+.002:assert frames==math.ceil(m['duration']*fps-1e-7)
 subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(video),'-f','null','-'],check=True)
 w0=wave(root/m['audio_path'],a.start);w1=wave(video);n=min(len(w0),len(w1))
 assert n>0 and abs(len(w1)/16000-min(vd,len(w0)/16000))<.08,'Audio duration mismatch'
 x=w0[:n];y=w1[:n];corr=None;silent=float(np.sqrt(np.mean(x*x)))<1e-6
 if silent:assert np.sqrt(np.mean(y*y))<1e-5,'Silent fixture changed audio'
 else:
  corr=float(np.corrcoef(x,y)[0,1])
  if not math.isfinite(corr) or corr<.90:raise RuntimeError(f'Audio changed/misaligned, waveform correlation {corr}')
 brand=watermark_metadata(root/'assets')
 assert brand['source_sha256']==m['watermark']['source_sha256'],'Watermark source assets changed'
 assert m==timeline['meta'],'Project/timeline metadata mismatch'
 diagnostic=bool(m.get('diagnostic_only'))
 brand_qa=verify_watermark(video,int(v['width']),int(v['height']),vd,root/'assets',diagnostic_only=diagnostic)
 (out/'watermark.json').write_text(json.dumps(brand_qa,indent=2))
 assert brand_qa['static_screen_position_pass'],'NgodeAI logo/wordmark missing, moved, or cropped in native decoded frames'
 if diagnostic:assert brand_qa['review_label_pass'],'Diagnostic SYNC REVIEW label missing from decoded preview'
 times=np.linspace(min(.25,vd*.03),max(.25,vd-.20),12);sheet=Image.new('RGB',(4*180,3*345),'#0a0c10');d=ImageDraw.Draw(sheet)
 for i,t in enumerate(times):
  path=out/f'frame-{i:02}.jpg';subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=180:320',str(path)],check=True)
  x=(i%4)*180;y=(i//4)*345;sheet.paste(Image.open(path),(x,y+21));d.text((x+4,y+4),f'{t+a.start:.2f}s',fill='white')
 sheet.save(out/'contact.jpg',quality=92)
 result=dict(video=str(video),title=m['title'],palette=m.get('palette','electric-blue'),width=v['width'],height=v['height'],fps=fps,frames=frames,duration=vd,audio_duration=float(aud['duration']),audio_start=float(aud['start_time']),audio_correlation=corr,silent_fixture=silent,glyphs=len(glyphs),source_audio_unchanged=True,exact_lyrics_unchanged=True,orbit_unchanged=True,caret_safe_pct=cam['caret_safe_pct_follow'],caret_visible_pct=cam['caret_visible_pct_follow'],watermark=brand_qa,diagnostic_only=diagnostic,alignment_status=m.get('alignmentReport',{}).get('status'),decode_pass=True,video_sha256=h(video),review_required=['Listen and compare phonetic typing, not beat guesses','Inspect contact sheet, and moving preview around row/scene transitions','Check crop, UI hover/selection and typography; fix before delivery'])
 (out/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
