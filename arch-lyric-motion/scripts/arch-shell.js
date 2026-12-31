import {createMicroUI} from './interactions.js';
/* Song-agnostic V7-native shell: actual acoustic glyph reveals, semantic neon,
 * dynamic workspace rows, simulated UI, and metadata for 3D caret tracking. */
export function createArchShell(images,CUES,rawEnv,createCanvas) {
 const W=836,H=1310, pal=['#56cde6','#f18eb4','#69dfaa','#edc56e','#93bee9','#c4a1e4'],white='#eee8ee',sub='#8e8698',violet='#bd98da',blue='#a7c5e6';
 const R=CUES.glyphRows, cuts=CUES.cuts, trans=CUES.transition_halfwidth; const duration=CUES.duration;
 const electricBlue=(CUES.meta?.palette??'electric-blue')==='electric-blue';
 const ui=createMicroUI(CUES,createCanvas);
 const neonPal=['#16efff','#ff43bf','#41ffa7','#ffd257','#67b7ff','#bc77ff'];
 const births=R.flatMap((r,j)=>r.words.flatMap((w,wi)=>w.reveal.map(t=>({t,col:neonPal[(j*2+wi)%6]}))));
 const clip=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
 const ease=x=>{let u=clip(x);return u*u*u*(u*(u*6-15)+10)};
 const lerp=(a,b,f)=>a+(b-a)*f;
 const heat=a=>ease((a+.006)/.060)*(1-ease(a/.315));
 function pulse(t){let b=rawEnv.kick_120hz||rawEnv.bass||[],u=t*120,i=Math.floor(u);
   return clip(.6*lerp(b[clip(i,0,b.length-1)]||0,b[clip(i+1,0,b.length-1)]||0,u-i)+.4*lerp(b[clip(i-6,0,b.length-1)]||0,b[clip(i-5,0,b.length-1)]||0,u-i));
 }
 function recent(t){let k=0;for(const q of births) if(q.t<=t+.002)k=Math.max(k,heat(t-q.t));return k;}
 
 function mix(a,b,v){let aa=parseInt(a.slice(1),16),bb=parseInt(b.slice(1),16);return '#'+[16,8,0].map(sh=>Math.round(lerp((aa>>sh)&255,(bb>>sh)&255,clip(v))).toString(16).padStart(2,'0')).join('')}
 const ft=(c,sz,w,font)=>{c.font=w+' '+sz+'px '+font+',monospace';c.textBaseline='top'};
 const wid=(c,s,sz,w,font)=>{ft(c,sz,w,font);return c.measureText(s).width};
 const txt=(c,x,y,s,sz,col,w=500,font='CascadiaCodeLocal')=>{ft(c,sz,w,font);c.fillStyle=col;c.fillText(s,x,y);return c.measureText(s).width};
 // Cache each luminous glyph on a small surface, rather than shadow-filtering a full workspace.
 // The glyph onset, fade envelope and neon color are identical to the direct shadow method.
 const glowCache=new Map();
 function glowTile(g,st){
   const key=[g.ch,st.font,st.sz,st.w,g.neon].join('|');if(glowCache.has(key))return glowCache.get(key);
   const pad=30,cv=createCanvas(Math.ceil(st.sz*1.4)+2*pad,Math.ceil(st.sz*1.7)+2*pad),cc=cv.getContext('2d');
   cc.shadowColor=g.neon;cc.shadowBlur=19;txt(cc,pad,pad,g.ch,st.sz,mix(g.neon,white,.40),st.w,st.font);
   cc.shadowBlur=0;const o={cv,pad};glowCache.set(key,o);return o;
 }
 const ga=(t,on,d)=>.5*(ease((t-on-1/240)/d)+ease((t-on+1/240)/d));
 function activePos(t){let p=0;for(let k=1;k<R.length;k++)p+=ease((t-R[k].start+.16)/.37);return p}
 const codeSyntax={
    0:{pre:[['const ','#c89aec'],['memory','#82caff'],[' = "','#c1cada']],post:'";'},
    1:{pre:[['if ','#f4b982'],['(cue','#79c5fa'],[' === "','#c1cada']],post:'")'},
    2:{pre:[['  await ','#c89aec'],['emit','#79c5fa'],['("','#c1cada']],post:'");'},
    3:{pre:[['return ','#c89aec'],['fade','#75e5b8'],['("','#c1cada']],post:'");'}
 };
 const rowAt=t=>Math.max(0,R.findLastIndex(r=>r.start<=t));
 const editorBase=Math.max(0,rowAt(cuts[2])-(R.length>1?1:0));
 function style(j,sc){
   const code=(sc===2||sc===3),relative=Math.max(0,j-editorBase),spec=code?codeSyntax[j===R.length-1?3:relative%4]:null,parts=spec?.pre||[];
   return {font:sc===1?'Grotesk':'CascadiaCodeLocal',sz:sc===1?39:code?28:32,w:sc===1?600:500,
     pre:parts.map(x=>x[0]).join(''),preParts:parts,post:spec?.post||''};
 }

 function layout(c,j,sc,t,x){
   let st=style(j,sc),r=R[j],g=[],cur=x,caret=x;
   const full=st.pre+r.text+st.post, avail=777-x;
   while(st.sz>17 && wid(c,full,st.sz,st.w,st.font)>avail)st.sz-=1;
   if(st.pre){cur+=wid(c,st.pre,st.sz,st.w,st.font);caret=cur}
   r.words.forEach((w,wi)=>{
      let col=pal[(j*2+wi)%6];
      const letters=w.graphemes||Array.from(w.word);
      for(let i=0;i<letters.length;i++){
         let ch=letters[i],on=w.reveal[i],d=w.fade[i],alpha=ga(t,on,d),adv=wid(c,ch,st.sz,st.w,st.font),p=ease((t-on)/d);
         const sy=w.syllables[w.syllableIndex[i]],accent=ease((t-sy[1]+.03)/.12)*(1-ease((t-sy[2])/.22));
         g.push({ch,x:cur,alpha,col:mix(col,white,.12+.42*accent),neon:neonPal[(j*2+wi)%6],glow:heat(t-on),birth:on});
         if(t>=on)caret=cur+adv*p;
         cur+=adv;
      }
      if(wi<r.words.length-1)cur+=wid(c,' ',st.sz,st.w,st.font);
   })
   let ended=t>r.end+.10;if(st.post&&ended)caret=cur+wid(c,st.post,st.sz,st.w,st.font);
   return {g,caret,st,ended,pos:cur};
 }
 function line(c,j,sc,t,x,y,p){
   let L=layout(c,j,sc,t,x),s=L.st,opacity=(.60+.40*ease(1-Math.abs(j-p)))*ease((t-R[j].start+.10)/.15);
   c.save();c.globalAlpha=opacity;
   if(s.pre){let xx=x;for(const [token,col] of s.preParts)xx+=txt(c,xx,y,token,s.sz,col,s.w,s.font);}
   for(let g of L.g)if(g.alpha>.001){
     const h=g.glow;
     if(h>.008){
       c.save();c.globalAlpha=opacity*g.alpha*(.52+.40*h);
       const o=glowTile(g,s);c.drawImage(o.cv,g.x-o.pad,y-o.pad);c.restore();
     }
     c.globalAlpha=opacity*g.alpha;txt(c,g.x,y,g.ch,s.sz,h>.001?mix(g.col,mix(g.neon,white,.42),h*.90):g.col,s.w,s.font);
   }
   if(s.post&&L.ended){c.globalAlpha=opacity;txt(c,L.pos,y,s.post,s.sz,blue,s.w,s.font)}
   c.restore();return L;
 }
 function caret(c,sc,t,inds,y,x,p,L){
   let cl=clip(p,inds[0],inds.at(-1)),lo=Math.floor(cl),hi=Math.ceil(cl),a=L[lo]||layout(c,lo,sc,t,x),b=L[hi]||layout(c,hi,sc,t,x),u=cl-lo,xx=lerp(a.caret,b.caret,u),yy=lerp(y(lo),y(hi),u),col=mix(pal[lo%6],pal[hi%6],u);
   const h=recent(t),v=pulse(t),ncol=mix(neonPal[lo%6],neonPal[hi%6],u);
   c.save();const cx=xx+2,cy=yy+1,hh=b.st.sz*1.04;
   // A continuous caret with a short, local light trail on actual keystrokes.
   c.fillStyle=ncol;for(const [spread,alpha] of [[7,.05],[4,.09],[2,.15],[0,.35]]){
     c.globalAlpha=alpha*(.87+.65*h);c.fillRect(cx-1-spread,cy+1-spread*.25,4.2+2*spread,hh-1+spread*.5);
   }
   c.globalAlpha=.74+.18*h+.04*v;c.fillStyle=mix(ncol,white,.45*h);c.fillRect(cx,cy,2.5,hh);
   if(h>.02){c.globalAlpha=.20*h;for(let k=1;k<=3;k++){c.fillStyle=ncol;c.fillRect(cx-k*2.7,cy+2+k*.6,1.2,hh-4-k*1.2)}}
   c.restore()
 }
 function bands(t){let f=Math.floor(t*60),u=t*60-f,s=CUES.spectrum||[],a=s[Math.min(s.length-1,Math.max(0,f))]||Array(38).fill(.35),b=s[Math.min(s.length-1,Math.max(0,f+1))]||a;return a.map((x,i)=>lerp(x,b[i]||0,u))}
 function meter(c,t,x,y,w,n=37,h=14){
     const a=bands(t),bt=pulse(t);for(let j=0;j<n;j++){let v=a[Math.min(a.length-1,j)],kmax=Math.max(0,Math.round(v*h)),gap=w/n;
       for(let k=0;k<kmax;k++){c.fillStyle=k<5?'#20d7ee':k<10?'#52fba2':k<13?'#ffce56':'#f970d9';c.fillRect(x+j*gap,y-k*6.5,gap-3,3.7)}
       if(kmax>=5){c.save();c.globalAlpha=.32+.26*bt;c.fillStyle='#eaffff';c.fillRect(x+j*gap,y-(kmax-1)*6.5,gap-3,1.0);c.restore()}
     }
   }
 function wave(c,t,x,y,w,h){let a=bands(t);for(let j=0;j<54;j++){let v=(.1+.9*a[j*7%a.length])*h;c.fillStyle=mix(pal[(j/15|0)%6],neonPal[(j/15|0)%6],.42);c.fillRect(x+w*j/54,y-v,2.1,2*v)}}
 function rrPath(c,x,y,w,h,r){
   c.beginPath();c.moveTo(x+r,y);c.lineTo(x+w-r,y);c.quadraticCurveTo(x+w,y,x+w,y+r);c.lineTo(x+w,y+h-r);
   c.quadraticCurveTo(x+w,y+h,x+w-r,y+h);c.lineTo(x+r,y+h);c.quadraticCurveTo(x,y+h,x,y+h-r);c.lineTo(x,y+r);c.quadraticCurveTo(x,y,x+r,y);
 }
 function chrome(c,t,sc){
   const colors=electricBlue?['#1ab8ff','#327bff','#429fff','#11c9ff']:['#11e4ff','#ff52bc','#bc7dff','#ffd45d'],ac=colors[sc],bt=pulse(t),h=recent(t);
   const boxes=sc===3?[[34,114,768,702,ac],[34,845,768,359,electricBlue?'#2de3ff':'#52ffd2']]:[[34,114,768,1081,ac]];
   c.save();
   for(let i=0;i<boxes.length;i++){
     const [x,y,w,ht,col]=boxes[i];rrPath(c,x,y,w,ht,12);
     for(const [ww,aa] of [[12,.047],[7,.10],[3.6,.26],[1.45,.77]]){c.lineWidth=ww;c.strokeStyle=col;c.globalAlpha=aa*(.90+.13*bt+.09*h);c.stroke()}
     // Local moving glass reflection: no strobe, no fullscreen overlay.
     const ph=(t*.23+.29*i+.115*sc)%1,px=x+14+(w-28)*ph;
     const grad=c.createLinearGradient(px-64,y,px+64,y);
     grad.addColorStop(0,col+'00');grad.addColorStop(.42,col+'c0');grad.addColorStop(.5,'#efffff');grad.addColorStop(.58,col+'c0');grad.addColorStop(1,col+'00');
     c.globalAlpha=.31+.22*bt;c.fillStyle=grad;c.fillRect(Math.max(x+12,px-64),y-1,Math.min(x+w-12,px+64)-Math.max(x+12,px-64),2.1);
     const scanY=y+14+((t*.19+.17*i)%1)*(ht-28);c.globalAlpha=.022+.013*bt;c.fillStyle=col;c.fillRect(x+12,scanY,w-24,2.0)
   }
   // The Waybar indicator nearest the currently focused workspace flickers only mildly with real music energy.
   c.globalAlpha=.14+.09*bt;rrPath(c,23,25,789,42,12);c.strokeStyle=ac;c.lineWidth=3;c.stroke();
   const ledX=220+sc*18;c.fillStyle=ac;for(const [rad,alpha] of [[11,.06],[8,.11],[5.3,.28],[4.3,.62]]){
    c.globalAlpha=alpha*(.90+.18*bt);c.beginPath();c.arc(ledX,46,rad,0,Math.PI*2);c.fill();
   }
   c.restore();
 }
 // A single shared pane state feeds both rendering and camera metadata.
 function paneState(t,sc){
   let p=clip(activePos(t),0,R.length-1);
   if(sc===1){
     const y=k=>638+(k-p)*72,lo=Math.max(0,Math.floor(p)-4),hi=Math.min(R.length-1,Math.ceil(p)+5);
     return {p,y,x:84,inds:Array.from({length:hi-lo+1},(_,i)=>lo+i),base:0};
   }
   const cap=sc===0?3:sc===2?4:3,y0=[589,0,554,350][sc],dh=[48,0,55,67][sc];
   const sceneBase=sc===0?0:sc===2?editorBase:Math.max(0,rowAt(cuts[3])-1);
   const base=Math.max(Math.min(sceneBase,Math.floor(p)),p-(cap-1));
   const lo=Math.max(0,Math.floor(base)),hi=Math.min(R.length-1,Math.ceil(base+cap-1));
   const y=k=>y0+(k-base)*dh;
   return {p,y,x:124,inds:Array.from({length:hi-lo+1},(_,i)=>lo+i),base,y0,dh,cap};
 }
 function caretCoords(c,t,sc,state){
   const {p,inds,x,y}=state,cl=clip(p,inds[0],inds.at(-1)),lo=Math.floor(cl),hi=Math.ceil(cl),u=cl-lo;
   const a=layout(c,lo,sc,t,x),b=layout(c,hi,sc,t,x);
   return {x:lerp(a.caret,b.caret,u)+3.25,y:lerp(y(lo),y(hi),u)+1+b.st.sz*.52,row:p,sc};
 }
 function pane(c,t,sc){
   c.drawImage(images[sc],0,0,W,H);chrome(c,t,sc);ui.codeBase(c,t,sc);
   const state=paneState(t,sc),{p,y,x,inds}=state,L={};
   const meta={geometry:k=>{if(k<inds[0]||k>inds.at(-1)||k<0||k>=R.length)return null;let l=layout(c,k,sc,t,x);return {x,y:y(k),end:l.pos+wid(c,l.st.post,l.st.sz,l.st.w,l.st.font),height:l.st.sz+9}},caret:caretCoords(c,t,sc,state)};
   if(sc===1){
      c.save();c.beginPath();c.rect(75,475,693,540);c.clip();for(let k of inds){if(y(k)>405&&y(k)<1010)L[k]=line(c,k,sc,t,x,y(k),p)}caret(c,sc,t,inds,y,x,p,L);c.restore();
      c.fillStyle=electricBlue?'#203557':'#56445b';c.fillRect(81,1048,668,4);c.fillStyle=electricBlue?'#2eafff':'#ee83a9';c.fillRect(81,1048,668*clip(t/duration),4);ui.over(c,t,sc,meta);return;
   }
   const {y0,dh,cap}=state,lo=Math.floor(p),hi=Math.ceil(p),fr=p-lo,fy=y(p),co=mix(pal[lo%6],pal[hi%6],fr);
   c.save();c.globalAlpha=.20;c.fillStyle=co;c.fillRect(68,fy-3,700,41);
   const nco=mix(neonPal[lo%6],neonPal[hi%6],fr),hot=recent(t),bt=pulse(t);
   c.globalAlpha=.48+.20*hot;c.fillStyle=nco;c.fillRect(68,fy-3,3.1,41);
   c.globalAlpha=.12+.16*hot+.06*bt;c.fillRect(71,fy-3,697,1.2);c.fillRect(71,fy+37,697,1.2);
   c.restore();
   c.save();c.beginPath();c.rect(65,y0-7,699,dh*(cap-1)+46);c.clip();
   ui.under(c,t,sc,meta);
   for(let k of inds){
    if((sc===0&&t>=R[k].start-.25)||sc>=2)txt(c,sc===0?82:71,y(k)+6,String(k+(sc===0?1:9)).padStart(2,'0'),16,sub);
    L[k]=line(c,k,sc,t,x,y(k),p)
   }
   caret(c,sc,t,inds,y,x,p,L);c.restore();
   if(sc===0){meter(c,t,88,938,448);wave(c,t,603,967,146,47)}
   else if(sc===2){wave(c,t,84,987,658,12)}
   else {wave(c,t,76,1133,682,22);const sec=Math.floor(t);txt(c,80,1165,String(Math.floor(sec/60)).padStart(2,'0')+':'+String(sec%60).padStart(2,'0'),15,'#5ee3ab')}
   ui.over(c,t,sc,meta);
 }
  function draw(c,t){let sc=0,tr=-1;for(let i=1;i<4;i++){if(t>=cuts[i])sc=i;if(Math.abs(t-cuts[i])<=trans[i])tr=i}
   if(tr<0){pane(c,t,sc);return}
   const p=ease((t-cuts[tr]+trans[tr])/(2*trans[tr]));
   c.save();c.translate(-p*W,0);pane(c,t,tr-1);c.restore();
   c.save();c.translate((1-p)*W,0);pane(c,t,tr);c.restore();
 }

 // Export the exact insertion point from the same dynamic, measured layout.
 function track(c,t,sc){return caretCoords(c,t,sc,paneState(t,sc))}
 return {draw,track};
}
