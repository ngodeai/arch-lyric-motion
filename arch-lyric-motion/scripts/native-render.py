"""Native pixel renderer: upstream camera curves + physically curved ray/monitor intersection.
MIT upstream credited in LICENSE.upstream. Post-fx are CPU equivalents, not WebGL captures."""
import subprocess,os,cv2,sys,math,json,time
from pathlib import Path
import numpy as np
from watermark import Watermark,ReviewLabel
cv2.setNumThreads(1)
os.chdir(Path(__file__).resolve().parent)
W=int(os.getenv('WIDTH','480'));H=int(os.getenv('HEIGHT','854'));FPS=int(os.getenv('FPS','60'));START=int(os.getenv('START_FRAME','0'));N=int(os.environ['FRAME_COUNT']);CUES=json.load(open('assets/arch-timeline.json'))
OUT=os.getenv('OUT','sample-native.mp4')
aa=json.load(open('camera.json'));eye=np.array(aa['eye']).reshape(-1,3);tar=np.array(aa['target']).reshape(-1,3);rr=np.array(aa['roll']);ff=np.array(aa['fov']);focus=np.array(aa['focus']);SF=aa['fps']
CW,CH=836,1310;K=.00016
wm=Watermark(W,H,'assets')
label=ReviewLabel(W,H,'assets') if CUES['meta'].get('diagnostic_only') else None
gy,gx=np.mgrid[:H,:W].astype(np.float32);gridW=(W+7)//8;gridH=(H+7)//8;ryg,rxg=np.mgrid[:gridH,:gridW].astype(np.float32);ndx=(rxg+.5)*2/gridW-1;ndy=1-(ryg+.5)*2/gridH
rad=((gx-W*.5)/(W*.83))**2+((gy-H*.5)/(H*.90))**2;vig=np.repeat(np.uint8((1-.09*rad).clip(.78,1)*255)[:,:,None],3,axis=2)
def pose(i):
 k=min(len(eye)-2,max(0,i));e=eye[k];tr=tar[k];z=e-tr;z/=np.linalg.norm(z)
 x=np.cross([math.sin(rr[k]),math.cos(rr[k]),0],z);x/=np.linalg.norm(x);y=np.cross(z,x)
 tan=math.tan(ff[k]*math.pi/360);qx=ndx*tan*W/H;qy=(ndy+.06)*tan
 rx=(qx*x[0]+qy*y[0]-z[0]).astype(np.float32);ry=(qx*x[1]+qy*y[1]-z[1]).astype(np.float32);rz=(qx*x[2]+qy*y[2]-z[2]).astype(np.float32)
 a=K*rx*rx;b=2*K*e[0]*rx-rz;c=K*e[0]*e[0]-e[2]-3
 det=np.sqrt(np.maximum(1e-7,b*b-4*a*c));distance=(-2*c/(b+det+1e-8)).astype(np.float32)
 xx=(e[0]+distance*rx)/.76+418;yy=655-(e[1]+distance*ry)/.76
 return cv2.resize(xx.astype(np.float32),(W,H),interpolation=cv2.INTER_LINEAR),cv2.resize(yy.astype(np.float32),(W,H),interpolation=cv2.INTER_LINEAR),cv2.resize(np.abs(distance-focus[k]).astype(np.float32),(W,H),interpolation=cv2.INTER_LINEAR)
def render(tex,k):
 mx,my,d=pose(k);f0=cv2.remap(tex,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0))
 mx,my,d2=pose(k+1);f1=cv2.remap(tex,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0))
 f=cv2.addWeighted(f0,.5,f1,.5,0);d=(d+d2)*.5
 code=1.0/(1.0+math.exp(-max(-40,min(40,(k/120-CUES['cuts'][2])*7.0))))
 # Maintain the same 3D camera and neon; improve editor canvas legibility by easing optical blur down.
 if code>.003:f=cv2.addWeighted(f,1+.13*code,cv2.GaussianBlur(f,(3,3),.65),-.13*code,0)
 far=cv2.GaussianBlur(f,(9,9),1.85);amount=np.uint8(np.minimum(1,d/(130 if ff[k]<44 else 160))*255*(1-.29*code));amount=np.repeat(amount[:,:,None],3,axis=2)
 blend=cv2.add(cv2.multiply(far,amount,scale=1/255),cv2.multiply(f,255-amount,scale=1/255))
 emissive=cv2.subtract(blend,(100,100,100,0));halo=cv2.resize(cv2.GaussianBlur(cv2.resize(emissive,(W//2,H//2),interpolation=cv2.INTER_AREA),(0,0),1.4),(W,H),interpolation=cv2.INTER_LINEAR);blend=cv2.addWeighted(blend,1.0,halo,.20,0)
 # Additional saturated optical bloom; local to neon emitters, never a full-frame flash.
 hi=blend.max(axis=2);lo=blend.min(axis=2)
 mask=np.maximum(0,np.minimum(hi.astype(np.int16)-118,(hi.astype(np.int16)-lo.astype(np.int16))-36)).astype(np.float32)
 mg=np.minimum(1,mask/96);mask3=np.repeat(np.uint8(mg*255)[:,:,None],3,axis=2)
 gl=cv2.multiply(blend,mask3,scale=1/255)
 gh=cv2.resize(cv2.GaussianBlur(cv2.resize(gl,(W//3,H//3),interpolation=cv2.INTER_AREA),(0,0),2.0),(W,H),interpolation=cv2.INTER_LINEAR)
 blend=cv2.addWeighted(blend,1.,gh,.20,0)
 frame=wm.apply(cv2.multiply(blend,vig,scale=1/255))
 return label.apply(frame) if label else frame
if __name__=='__main__':
 env=os.environ.copy();p=subprocess.Popen(['node','native-shell.mjs'],stdout=subprocess.PIPE,env=env)
 enc=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-threads','2','-crf',os.getenv('CRF','17'),'-pix_fmt','yuv420p','-an','-movflags','+faststart',OUT],stdin=subprocess.PIPE)
 st=time.time();need=CW*CH*4
 for i in range(N):
  dat=p.stdout.read(need)
  if len(dat)!=need:raise RuntimeError('short frame')
  frame=np.frombuffer(dat,dtype=np.uint8).reshape(CH,CW,4)
  rgba=np.ascontiguousarray(frame[...,:3]);k=round((START+i)*SF/FPS);f=render(rgba,k)
  enc.stdin.write(f.tobytes())
  if i%30==0:print(i,N,round(time.time()-st,1),flush=True)
 enc.stdin.close();assert enc.wait()==0;assert p.wait()==0
