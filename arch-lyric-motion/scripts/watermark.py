"""Screen-space NgodeAI lockup using both supplied transparent PNGs.

Applied *after* the virtual monitor/camera, optical effects and vignette, so
logo is never tilted, blurred or shifted by camera. No opaque backing box.
"""
from pathlib import Path
from hashlib import sha256
import subprocess
import numpy as np
from PIL import Image,ImageFilter

ASSETS=('ngodeai-icon.png','ngodeai-wordmark.png')

def metadata(asset_dir='assets'):
    """Record original user-provided PNG identity in the editable project."""
    a=Path(asset_dir)
    return dict(brand='NgodeAI',composition='icon + wordmark',position='bottom-right',
                coordinate_space='screen',source_sha256={f:sha256((a/f).read_bytes()).hexdigest() for f in ASSETS},
                icon_height_fraction_width=.046,margin_right_fraction_width=.035,
                margin_bottom_fraction_width=.038)

class Watermark:
    """Cache a small precomputed transparent overlay; composite RGB uint8 in place."""
    def __init__(self,width,height,asset_dir='assets'):
        self.width,self.height=width,height
        self.asset_dir=Path(asset_dir)
        scale=width/480
        icon_h=max(10,round(width*.046)) # 22 px at approved 480x854
        word_h=max(7,round(icon_h*.68))
        pad=max(2,round(4*scale));gap=max(2,round(6*scale))
        mx=max(pad+2,round(width*.035));my=max(pad+2,round(width*.038))
        def load(name,h):
            im=Image.open(self.asset_dir/name).convert('RGBA')
            im=im.crop(im.getchannel('A').getbbox())
            w=max(1,round(im.width*h/im.height))
            return im.resize((w,h),Image.Resampling.LANCZOS)
        icon,word=load(ASSETS[0],icon_h),load(ASSETS[1],word_h)
        lock_w=icon.width+gap+word.width;lock_h=max(icon.height,word.height)
        # Padding only contains the soft local shadow; it is otherwise transparent.
        ww,hh=lock_w+2*pad,lock_h+2*pad
        self.x=width-mx-lock_w-pad;self.y=height-my-lock_h-pad
        if self.x<0 or self.y<0 or self.x+ww>width or self.y+hh>height:
            raise ValueError('Watermark layout outside output frame')
        pos=[(pad,pad+(lock_h-icon.height)//2),(pad+icon.width+gap,pad+(lock_h-word.height)//2)]
        front=Image.new('RGBA',(ww,hh))
        self.component_masks=[];self.component_bounds={}
        for im,(x,y),f in zip([icon,word],pos,ASSETS):
            front.alpha_composite(im,(x,y))
            m=np.zeros((hh,ww),bool);m[y:y+im.height,x:x+im.width]=np.asarray(im.getchannel('A'))>=200
            if m.sum()<2:raise ValueError(f'Watermark {f} too small to be readable')
            self.component_masks.append(m)
            self.component_bounds[f]=[self.x+x,self.y+y,self.x+x+im.width,self.y+y+im.height]
        # A tiny optical shadow improves white-letter contrast on bright UI.
        # Do not add a rectangular badge; source red-white colors and alpha retain fidelity.
        shadow=Image.new('L',(ww,hh));shadow.paste(front.getchannel('A'),(0,max(1,round(scale))))
        shadow=shadow.filter(ImageFilter.GaussianBlur(max(.65,1.15*scale))).point(lambda a:round(a*.34))
        rgba=Image.new('RGBA',(ww,hh),(0,0,0,0));rgba.putalpha(shadow);rgba.alpha_composite(front)
        arr=np.array(rgba,dtype=np.float32)/255
        self.alpha=arr[...,3:4]
        self.premultiplied=arr[...,:3]*self.alpha*255
        self.shape=(hh,ww);self.front=np.asarray(front,dtype=np.float32)
        self.expected=metadata(asset_dir)
        self.expected.update(bounds=self.component_bounds,overlay_rect=[self.x,self.y,self.x+ww,self.y+hh],
                             frame_size=[width,height],right_margin=mx,bottom_margin=my)
        # Crop exact logo footprint for debug/visual inspection.
        self.rgba=rgba

    def apply(self,frame):
        hh,ww=self.shape
        roi=frame[self.y:self.y+hh,self.x:self.x+ww,:]
        roi[:]=np.clip(np.round(roi*(1-self.alpha)+self.premultiplied),0,255).astype(np.uint8)
        return frame

    def preview_on_background(self,color=(20,25,38)):
        """A local helper for the reusable skill test; not final output."""
        im=Image.new('RGB',(self.width,self.height),color)
        return Image.fromarray(self.apply(np.asarray(im).copy()))

def verify_video(video,width,height,duration,asset_dir='assets',samples=5,diagnostic_only=False):
    """Check template pixels in native-resolution decoded frames, not a mock preview.
    
    H264/YUV420 blends chroma nearby; compare opaque source pixels with tolerant
    error and test 3px displaced templates against the expected static position.
    Only visible core pixels are evaluated, so moving backgrounds may vary.
    """
    wm=Watermark(width,height,asset_dir);hh,ww=wm.shape
    label=ReviewLabel(width,height,asset_dir) if diagnostic_only else None; label_results=[]
    times=np.linspace(min(.05,duration/4),max(min(.05,duration/4),duration-min(.08,duration/4)),samples)
    results=[]
    for t in times:
        data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(float(t)),'-i',str(video),
                                      '-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'])
        frame=np.frombuffer(data,np.uint8).reshape(height,width,3)
        if label:label_results.append(label.verify_frame(frame))
        # Score only the source pixels that are opaque enough and robust.
        targets=wm.front[...,:3]
        def errors(dx,dy):
            x,y=wm.x+dx,wm.y+dy
            tile=frame[y:y+hh,x:x+ww].astype(np.float32)
            if tile.shape[:2]!=(hh,ww):return [1e3,1e3]
            delta=np.abs(tile-targets).mean(axis=2)
            return [float(delta[m].mean()) for m in wm.component_masks]
        match=errors(0,0);d=max(2,round(width/160))
        alternatives=[errors(dx,dy) for dx,dy in [(-d,0),(d,0),(0,-d),(0,d)]]
        baseline=float(np.mean(match));offset_best=min(float(np.mean(x)) for x in alternatives)
        # Per-component MAE bound tolerates tiny-font chroma bleed; expected
        # position must match at least as well as an intentional displacement.
        # Slight tie is allowed for very low-res previews.
        ok=all(v<92 for v in match) and baseline<=offset_best+8
        results.append(dict(time_s=round(float(t),3),icon_mae=round(match[0],2),
                            wordmark_mae=round(match[1],2),expected_position_mae=round(baseline,2),
                            shifted_best_mae=round(offset_best,2),pass_check=bool(ok)))
    return dict(**wm.expected,decoded_sample_count=len(results),samples=results,
                static_screen_position_pass=all(r['pass_check'] for r in results),
                diagnostic_only=bool(diagnostic_only),review_label_samples=label_results,
                review_label_pass=all(r['pass_check'] for r in label_results) if diagnostic_only else None)

class ReviewLabel:
    """Deliberately distinct, fixed screen-space diagnostic-only label."""
    def __init__(self,width,height,asset_dir='assets'):
        from PIL import ImageDraw,ImageFont
        self.x=max(5,round(width*.030));self.y=max(5,round(width*.033))
        fs=max(8,round(width*.026));pad=max(3,round(width*.012))
        f=ImageFont.truetype(str(Path(asset_dir)/'DejaVuSansMono-Bold.ttf'),fs)
        tx='SYNC REVIEW';bb=f.getbbox(tx)
        w=round(f.getlength(tx))+2*pad;h=(bb[3]-bb[1])+2*pad
        layer=Image.new('RGBA',(w,h))
        draw=ImageDraw.Draw(layer)
        draw.rounded_rectangle((0,0,w-1,h-1),radius=max(2,pad),fill=(23,20,32,242),
                               outline=(246,192,73,255),width=max(1,round(width/480)))
        draw.text((pad,pad-bb[1]),tx,font=f,fill=(255,219,123,255))
        arr=np.asarray(layer,dtype=np.float32)
        self.shape=arr.shape[:2];self.expected=arr
        self.alpha=arr[...,3:4]/255;self.premul=arr[...,:3]*self.alpha
        self.mask=arr[...,3]>=225
    def apply(self,frame):
        h,w=self.shape;roi=frame[self.y:self.y+h,self.x:self.x+w]
        roi[:]=np.clip(np.round(roi*(1-self.alpha)+self.premul),0,255).astype(np.uint8)
        return frame
    def verify_frame(self,frame):
        h,w=self.shape;roi=frame[self.y:self.y+h,self.x:self.x+w].astype(np.float32)
        err=float(np.abs(roi-self.expected[:,:,:3]).mean(axis=2)[self.mask].mean())
        return dict(label='SYNC REVIEW',bounds=[self.x,self.y,self.x+w,self.y+h],mae=round(err,2),pass_check=err<65)
