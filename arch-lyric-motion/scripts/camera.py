#!/usr/bin/env python3
"""Create a global, varied 120Hz orbit + V7 measured-caret translation."""
import json, math, subprocess, hashlib
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
def load(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,separators=(',',':')))
a=load('assets/arch-timeline.json');dur=a['duration'];cuts=np.asarray(a['cuts']);p=load('assets/camera-preset.json')
P=np.asarray(p['poses']); phases=np.asarray(p['phase_cuts']);FS=120;N=math.ceil(dur*FS)+3;T=np.arange(N)/FS;clampT=np.clip(T,0,dur)
def ease(x):x=np.clip(x,0.,1.);return x*x*x*(10+x*(6*x-15))
# For typical 18–34s shorts, keep the original varied 21-pose style, warped
# to real workspace boundaries. For vastly different lengths pick the
# appropriate number of distributed, non-repetitive orbit shots.
if 18<=dur<=34:
 times=np.interp(P[:,0],phases,cuts);points=np.c_[times,P[:,1:]]
else:
 n=max(3,round(dur/1.28)+1)
 # Uneven 0.7–1.9s-ish directional crossings for normal pacing.
 cadence=np.array([.76,1.18,1.64,.82,1.52,1.26,1.8,.85,1.64,1.02,1.42,1.69,.88,1.43])
 times=np.r_[0,np.cumsum(np.resize(cadence,n-1))];times*=dur/times[-1]
 phase=np.interp(times,cuts,phases)
 baseline=CubicSpline(P[:,0],P[:,1:],axis=0,bc_type='natural')(phase)
 for i in range(n):
  q=P[(i*3)%len(P),1:]
  baseline[i,2]=np.clip(q[2],695,1200);baseline[i,3]=(-1 if i%2==0 else 1)*max(.19,abs(q[3]));baseline[i,4]=q[4];baseline[i,5]=q[5];baseline[i,6]=q[6]
 for cut in cuts[1:4]:
  k=int(np.argmin(abs(times-cut)));baseline[k,2]=max(970,baseline[k,2])
 baseline[0]=P[0,1:];baseline[-1,2]=1250
 points=np.c_[times,baseline]
q=CubicSpline(points[:,0],points[:,1:],axis=0,bc_type='natural')(clampT)
x,y,dist,yaw,pitch,roll,fov=q.T
dist=np.clip(dist,650,1500);fov=np.clip(fov,38,49)
K=.00016
target=np.c_[(x-418)*.76,(655-y)*.76,np.zeros(N)];target[:,2]=K*target[:,0]**2-3
eye=target+np.c_[np.sin(yaw)*np.cos(pitch)*dist,np.sin(pitch)*dist,np.cos(yaw)*np.cos(pitch)*dist];focus=dist+8*np.sin(T*.50+.2)
base=dict(eye=eye.ravel().tolist(),target=target.ravel().tolist(),roll=roll.tolist(),fov=fov.tolist(),focus=focus.tolist(),fps=FS)
write('camera-base.json',base);subprocess.run(['node','export-caret.mjs'],check=True)
coords=np.asarray([[[c['x'],c['y']] for c in row] for row in load('caret-120hz.json')]);V=eye-target
Z=V/dist[:,None];X=np.cross(np.c_[np.sin(roll),np.cos(roll),np.zeros(N)],Z);X/=np.linalg.norm(X,axis=1)[:,None];Y=np.cross(Z,X)
def world(xy):
 px,py=xy.T;xx=(px-418)*.76;yy=(655-py)*.76
 return np.c_[xx,yy,K*xx*xx-3]
def project(q,e):
 v=q-e;den=-np.einsum('ij,ij->i',v,Z);tan=np.tan(fov*np.pi/360)
 vx=np.einsum('ij,ij->i',v,X)/den/tan/(480/854)
 vy=np.einsum('ij,ij->i',v,Y)/den/tan-.06
 return np.c_[(vx+1)/2,(1-vy)/2]
sc=np.searchsorted(cuts[1:4],T,side='right');idx=np.arange(N);raw=coords[idx,sc].copy();virtual=raw.copy();broad=np.zeros(N)
for j in range(1,4):
 c=cuts[j];h=a['transition_halfwidth'][j];phase=ease((T-c+h)/(2*h));within=np.abs(T-c)<=h
 virtual[within]=(1-phase[within,None])*coords[within,j-1]+phase[within,None]*coords[within,j]
 raw[within&(sc==j-1),0]-=phase[within&(sc==j-1)]*836;raw[within&(sc==j),0]+=(1-phase[within&(sc==j)])*836
 broad=np.maximum(broad,np.exp(-.5*((T-c)/(h*.58))**4))
ui=np.zeros(N)
for k in ['launch0','launch1','launch2']:
 e=a['uiEvents'].get(k)
 if e:ui=np.maximum(ui,ease((T-e['start']+.15)/.15)*ease((e['end']+.15-T)/.15))
# Same V7 two-pass smoothing, adaptive attack for short intros.
smooth=gaussian_filter1d(virtual,.12*FS,axis=0,mode='nearest',truncate=3.8)
px=.56+.07*ease((smooth[:,0]-460)/270);py=.535
qx=(2*px-1)*np.tan(fov*np.pi/360)*480/854;qy=(1-2*py+.06)*np.tan(fov*np.pi/360)
goal=world(smooth)-dist[:,None]*(qx[:,None]*X+qy[:,None]*Y)
alpha=(.96-.10*ease((dist-850)/350))*ease((T-min(.12,dur*.01))/min(.95,dur*.12))*(1-.54*broad)*(1-.20*ui)
shift=gaussian_filter1d((goal-target)*alpha[:,None],.065*FS,axis=0,mode='nearest',truncate=3.8)
newt=target+shift;newe=eye+shift
final=dict(base,eye=newe.ravel().tolist(),target=newt.ravel().tolist());write('camera.json',final)
p0=project(world(raw),eye);p1=project(world(raw),newe);first=a['glyphRows'][0]['start']
mask=(T>=max(first,min(1.1,dur*.15)))&(T<=dur)&(broad<.10)&(ui<.4)
if not mask.any():mask=(T<=dur)&(broad<.5)
safe=lambda v:(v[:,0]>=.32)&(v[:,0]<=.72)&(v[:,1]>=.39)&(v[:,1]<=.68)
visible=lambda v:(v[:,0]>=0)&(v[:,0]<=1)&(v[:,1]>=0)&(v[:,1]<=1)
report={'camera_samples':len(T),'duration':dur,'orbit_vector_error':float(np.max(abs((newe-newt)-V))),'roll_fov_focus_exact':all(final[k]==base[k] for k in ['roll','fov','focus']),'caret_safe_pct_base':float(100*np.mean(safe(p0)[mask])),'caret_safe_pct_follow':float(100*np.mean(safe(p1)[mask])),'caret_visible_pct_follow':float(100*np.mean(visible(p1)[mask])),'glyph_count':sum(len(w['reveal']) for r in a['glyphRows']for w in r['words']),'timeline_sha256':hashlib.sha256(Path('assets/arch-timeline.json').read_bytes()).hexdigest(),'sampled_projection':[]}
for i in np.linspace(0,len(T)-3,16,dtype=int):report['sampled_projection'].append({'t':round(float(T[i]),4),'pane':int(sc[i]),'caret':raw[i].round(2).tolist(),'before':p0[i].round(3).tolist(),'follow':p1[i].round(3).tolist()})
write('QA_camera.json',report);assert report['orbit_vector_error']<1e-8 and report['roll_fov_focus_exact']
if report['caret_visible_pct_follow']<90:print('WARNING: camera tracking needs review; inspect preview & adjust cuts/row lengths before delivery')
print(json.dumps({k:v for k,v in report.items() if k!='sampled_projection'},indent=2))
