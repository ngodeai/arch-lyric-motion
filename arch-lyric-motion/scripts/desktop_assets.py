from pathlib import Path
import os,sys,math,json,subprocess
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
meta=json.load(open('project.json'))
TITLE=meta['title']; SUB=meta['subtitle']; SLUG=meta['slug']; STEM=meta['identifier']
BLUE=meta.get('palette','electric-blue')=='electric-blue'
def skin(blue,pink):return blue if BLUE else pink

W,H=480,854;FPS=60;CW,CH=836,1310
A=(79,207,226);M=(238,129,168);G=(108,221,179);Y=(240,202,112);V=(189,153,231);B=(131,170,227);F=(233,227,236);S=(151,146,162);D=(95,88,109);BG=skin((13,19,32),(26,24,35));UIB=skin((71,184,255),M)
PL=[A,M,G,Y,B,V]
def blend(a,b,f):return tuple(int(x+(y-x)*f) for x,y in zip(a,b))
def cl(x):return max(0,min(1,x))
def ease(x):x=cl(x);return x*x*(3-2*x)
@lru_cache(None)
def ft(size,f='m'):
 return ImageFont.truetype('assets/'+{'m':'DejaVuSansMono','b':'DejaVuSansMono-Bold','s':'SpaceGrotesk_400Regular','h':'SpaceGrotesk_700Bold'}[f]+'.ttf',int(size))
def text(d,x,y,s,sz=16,c=F,f='m'):d.text((x,y),s,font=ft(sz,f),fill=c)
def tw(s,sz,f='m'):return ft(sz,f).getlength(s)
def fit(d,x,y,s,maxw,sz,c=F,f='m',minsz=11):
 while sz>minsz and tw(s,sz,f)>maxw:sz-=1
 while len(s)>1 and tw(s+'…',sz,f)>maxw:s=s[:-1]
 if tw(s,sz,f)>maxw:s=s[:max(1,len(s)//2)]
 text(d,x,y,s,sz,c,f)
def short(s,maxlen):return s if len(s)<=maxlen else s[:maxlen-1]+'…'
def rich(d,x,y,parts,sz=18,f='m'):
 for s,c in parts:text(d,x,y,s,sz,c,f);x+=tw(s,sz,f)
 return x
def box(d,bg,co,fill,r=8):d.rounded_rectangle(bg,r,fill=fill,outline=co,width=2)
def chip(d,x,y,ss,c,b,sz=13):
 w=tw(ss,sz,'b')+15;d.rounded_rectangle((x,y,x+w,y+sz+8),4,fill=b);text(d,x+7,y+2,ss,sz,c,'b')
def arch(d,x,y,h):
 pts=[(.48,0),(.65,.4),(.58,.35),(1,1),(.65,.85),(.58,.70),(.50,.67),(.42,.72),(.36,.86),(0,1),(.30,.44),(.39,.51),(.33,.38)]
 d.polygon([(x+h*a,y+h*b)for a,b in pts],fill=A)
def wall():
 y,x=np.mgrid[:CH,:CW].astype('float32');u=x/CW;v=y/CH
 if BLUE:
  c=np.array([12,55,143])*(1-u[...,None])+np.array([5,19,54])*u[...,None];c=c*(1-v[...,None])+np.array([4,10,25])*v[...,None]
  g=np.exp(-((u-.15)**2/.085+(v-.10)**2/.062));c+=g[...,None]*np.array([0,12,30]);c+=np.random.default_rng(6).normal(0,1.1,(CH,CW,1));c=np.clip(c,0,255)
 else:
  c=np.array([163,67,109])*(1-u[...,None])+np.array([90,57,118])*u[...,None];c=c*(1-v[...,None])+np.array([43,41,70])*v[...,None];c+=np.random.default_rng(6).normal(0,1.1,(CH,CW,1))
 im=Image.fromarray(np.uint8(c));d=ImageDraw.Draw(im)
 for k in range(3):
  pts=[(x,1010+k*75-64*math.sin(x/148+k)-17*math.sin(x/47+.2*k))for x in range(-10,CW+11,10)]
  d.polygon(pts+[(CW,CH),(0,CH)],fill=skin((11-k*2,25-k*4,54-k*7),(58-k*7,45-k*5,80-k*5)))
 return im
WALL=wall()
def desk(title,accent,second=False):
 im=WALL.copy();d=ImageDraw.Draw(im);box(d,(22,24,813,67),skin((31,101,171),(98,72,94)),skin((7,18,40),(48,32,50)),12);arch(d,40,33,26);text(d,88,38,'hyprland',15,S,'b')
 for k in range(4):d.ellipse((216+k*18,42,224+k*18,50),fill=skin((90,196,255),(224,178,199)) if k=={'kitty':0,'player':1,'nvim':2,'nvim + player':3}[title] else skin((29,55,89),(102,81,108)))
 text(d,314,37,title,16,F);text(d,622,38,'Arch-5G  78%  21:08',14,S)
 panes=[(34,114,802,1195)] if not second else [(34,114,802,816),(34,845,802,1204)]
 for k,(l,t,r,b) in enumerate(panes):
  box(d,(l+6,t+8,r+6,b+9),skin((5,13,28),(49,35,55)),skin((9,20,44),(54,39,58)),13);box(d,(l,t,r,b), skin((47,141,249) if k==0 else (53,207,252),accent if k==0 else G),BG,12)
 return im
def top(d,s,tag,ac):
 text(d,56,132,s,16,ac,'b');text(d,419,133,tag,14,S);d.line((47,171,789,171),fill=skin((40,69,104),(65,55,72)))
def art(n):
 y,x=np.mgrid[:n,:n];v=y/n;u=x/n
 c=np.array(skin([51,128,243],[230,173,162]))*(1-v[...,None])+np.array(skin([8,32,81],[126,112,158]))*v[...,None];c-=u[...,None]*skin([5,10,5],[20,9,0]);im=Image.fromarray(np.uint8(c));d=ImageDraw.Draw(im)
 d.rectangle((.07*n,.08*n,.24*n,.089*n),fill=skin((200,237,255),(37,45,59)))
 words=TITLE.upper().split()
 first=words[0] if words else 'LOCAL'; second=' '.join(words[1:]) or 'AUDIO'
 fit(d,.08*n,.13*n,first,.84*n,n*.13,skin((237,248,255),(42,43,62)),'h');fit(d,.08*n,.24*n,second,.84*n,n*.105,skin((237,248,255),(42,43,62)),'h')
 for j in range(16):d.line([(i,(.47+.10*math.sin(i/n*5.2)+.053*math.sin(i/n*12.8)+j*.013)*n)for i in range(0,n,2)],fill=blend(skin((6,24,62),(55,57,82)),skin((79,220,255),(226,184,157)),j/16),width=max(1,n//170))
 text(d,n*.075,n*.83,'ARCH / LOCAL AUDIO',n*.05,skin((222,243,255),(43,47,68)),'b');return im
def terminal():
 im=desk('kitty',A);d=ImageDraw.Draw(im);top(d,'1: zsh  ~/music/'+short(SLUG,17),'2: yazi      3: cava',S)
 text(d,78,193,'$ fastfetch',15,D)
 logo=['       /\\','      /  \\','     /    \\','    /  ,,  \\','   /  |  |  \\','  /_-\'    \'-_\\']
 for i,s in enumerate(logo):text(d,85,232+27*i,s,23,A)
 text(d,384,215,'arch@hyprland',20,G,'b')
 for k,(a,b) in enumerate([('OS','Arch Linux x86_64'),('Kernel','Linux · rolling'),('WM','Hyprland (Wayland)'),('Shell','zsh / kitty'),('Audio','PipeWire · stereo'),('Music',short(TITLE,24))]):
  text(d,384,252+k*27,a,16,A,'b');text(d,471,252+k*27,b,16,F)
 for k,col in enumerate(PL+[G,F]):d.ellipse((386+k*25,432,398+k*25,444),fill=col)
 d.line((66,475,768,475),fill=skin((34,55,89),(65,54,72)));rich(d,73,492,[('╭─ arch  ',A),('~/music/'+short(SLUG,15)+'  ',B),('main *  ',Y),('pipewire 48kHz',G)],17,'b')
 text(d,74,536,'$ lyricctl play '+short(SLUG,28)+' --live',16,S)
 box(d,(63,798,568,1141),skin((24,54,94),(57,51,68)),skin((10,18,33),(21,22,33)));chip(d,82,788,'btop++ · cpu 46°C',A,(20,23,33))
 box(d,(583,798,772,1141),skin((24,54,94),(57,51,68)),skin((10,18,33),(21,22,33)));chip(d,603,788,'cava',G,(20,23,33))
 text(d,87,967,'PID     PROGRAM        MEM      CPU',13,D)
 for k,ss in enumerate(['1044    Hyprland       148M     4.6%','1158    kitty           96M     2.4%','1251    pipewire        42M     1.8%','1309    waybar          54M     0.9%']):
  yy=999+k*30
  if k==0:d.rectangle((76,yy-2,550,yy+21),fill=(30,50,58))
  text(d,87,yy,ss,14,A if k==0 else S)
 text(d,71,1161,'NORMAL  |  '+short(TITLE,26)+'  •  pipewire',14,D);return im
def player():
 im=desk('player',M);d=ImageDraw.Draw(im);top(d,'‹  ›   player.local / lyrics','pipewire  ·  stereo',S)
 y,x=np.mgrid[:982,:744];q=np.exp(-((x/790)**2+(y/610)**2));arr=np.uint8(np.array(skin([7,14,29],[23,21,30]))+q[...,None]*skin([8,29,65],[40,13,22]));im.paste(Image.fromarray(arr),(46,180))
 im.paste(art(173),(76,215));d=ImageDraw.Draw(im);chip(d,280,216,'● LIVE LYRICS',Y,skin((14,34,63),(70,47,52)));fit(d,277,250,TITLE,480,48,F,'h');fit(d,280,317,SUB,480,23,UIB,'h');text(d,280,359,'Local audio  /  Stereo',16,S)
 d.line((75,428,764,428),fill=skin((33,76,126),(88,60,77)));fit(d,79,452,'LYRICS   /   '+TITLE.upper(),670,16,UIB,'b')
 d.line((74,1085,764,1085),fill=skin((30,67,114),(82,54,71)));text(d,80,1114,'♫  NOW PLAYING',16,G,'b');text(d,572,1114,'LOCAL / STEREO',14,S);return im
def editor():
 im=desk('nvim',V);d=ImageDraw.Draw(im);top(d,'●  '+short(STEM,25)+'.ts','init.lua   hyprland.conf',A);text(d,71,197,'src  ›  '+short(STEM,20)+'.ts  ›  ƒ chorus()',16,S)
 pre=[('import ',V,'{ lyrics, time } ',S,"from './track';",G),('import ',V,'{ pipewire } ',S,"from '@arch/audio';",G),('','','','','',''),('const ',M,'track = ',S,json.dumps(TITLE,ensure_ascii=False)+';',Y),('','','','','',''),('export async function ',V,'chorus',B,'() {',S),('  const ',V,'stream ',M,'= await pipewire.open();',A)]
 for i,line in enumerate(pre):
  yy=266+i*38;text(d,60,yy,str(i+1).rjust(2),15,D);parts=[(line[j],line[j+1])for j in [0,2,4]if line[j]];rich(d,121,yy,parts,18)
 for i in range(7,19):text(d,60,266+i*38,str(i+1).rjust(2),15,D)
 for i,s in enumerate(['  await signal.hold();','  stream.commit(next);','  return track.play();','}']):text(d,121,836+i*37,s,17,D)
 box(d,(61,1011,772,1126),skin((34,61,103),(64,53,70)),skin((10,17,32),(21,21,32)));text(d,83,1034,'DIAGNOSTICS   ✓ 0 errors',15,G,'b');text(d,83,1074,'● pipewire.stream      connected',16,S)
 chip(d,57,1155,'NORMAL',F,(56,76,84));text(d,175,1157,'main  ✓ '+short(STEM,20)+'.ts  ·  0 errors',14,G);return im
def split():
 im=desk('nvim + player',Y,True);d=ImageDraw.Draw(im);top(d,'N  '+short(STEM,25)+'.ts  ·  chorus','001  /  UTF-8',Y)
 rich(d,83,245,[('export async function ',V),(STEM,B),('(you: Story) {',S)],18);rich(d,100,296,[('const ',V),('nextLine ',M),('= lyric.next();',S)],17)
 text(d,90,685,'  return stream.commit(nextLine);',17,D);text(d,90,723,'}',18,D)
 chip(d,51,770,'VISUAL',(45,36,42),Y);text(d,154,772,'main',16,G,'b');text(d,281,773,'✓ '+short(STEM,20)+'  ·  0 errors',14,Y)
 chip(d,65,837,'● music_player 0.20  ·  Rust TUI',G,(24,35,37),15);im.paste(art(175),(69,893))
 fit(d,274,903,TITLE,480,44,F,'h');fit(d,276,966,SUB,480,21,Y,'b');text(d,276,1014,'Device: PipeWire 48 kHz',15,G);text(d,276,1051,'State:  ▸ Playing',15,G)
 return im

if __name__=='__main__':
 for i,im in enumerate([terminal(),player(),editor(),split()]):im.save('assets/desktop'+str(i)+'.png')
