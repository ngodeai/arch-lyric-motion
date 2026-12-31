/* V6: localized simulated UI choreography on the same curved desktop.
 * Reference-derived gestures; no real app launches and no extra sung lyrics. */
export function createMicroUI(CUES,createCanvas){
 const codeCache={}; const E=CUES.uiEvents||{}, meta=CUES.meta, filename=meta.identifier+'.ts';
 const skin=(blue,pink)=>(meta.palette??'electric-blue')==='electric-blue'?blue:pink;
 const CY='#42d7ef',MG='#df9fff',Y='#f6d77b',GR='#66eab2',D='#8590a9',FG='#e4e5ef',BG='#1a1c29';
 const kw='#c99be8',fn='#82caff',str='#e7c76c',tp='#7ddfc3',pun='#a4adc5';
 const clip=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
 const ease=x=>{let u=clip(x);return u*u*u*(u*(u*6-15)+10)};
 const lerp=(a,b,p)=>a+(b-a)*p;
 const fade=(t,a,b,fi=.12,fo=.17)=>ease((t-a)/Math.min(fi,(b-a)*.3))*(1-ease((t-(b-Math.min(fo,(b-a)*.3)))/Math.min(fo,(b-a)*.3)));
 const active=(t,e)=>!!e&&e.start<=t&&t<=e.end;
 const span=e=>e.end-e.start;
 function rr(c,x,y,w,h,r=6){c.beginPath();c.moveTo(x+r,y);c.lineTo(x+w-r,y);c.quadraticCurveTo(x+w,y,x+w,y+r);c.lineTo(x+w,y+h-r);c.quadraticCurveTo(x+w,y+h,x+w-r,y+h);c.lineTo(x+r,y+h);c.quadraticCurveTo(x,y+h,x,y+h-r);c.lineTo(x,y+r);c.quadraticCurveTo(x,y,x+r,y)}
 function rect(c,x,y,w,h,col,border=null,r=6){rr(c,x,y,w,h,r);c.fillStyle=col;c.fill();if(border){c.strokeStyle=border;c.lineWidth=1;c.stroke()}}
 function tx(c,x,y,s,z=14,col=FG,w=500){c.font=w+' '+z+'px CascadiaCodeLocal,monospace';c.textBaseline='top';c.fillStyle=col;c.fillText(s,x,y);return c.measureText(s).width}
 function rich(c,x,y,tokens,z=19){for(let [s,col] of tokens)x+=tx(c,x,y,s,z,col);return x}
 function circle(c,x,y,r,col,alpha=1,stroke=null){c.save();c.globalAlpha*=alpha;c.beginPath();c.arc(x,y,r,0,2*Math.PI);if(col){c.fillStyle=col;c.fill()}if(stroke){c.strokeStyle=stroke;c.lineWidth=1.3;c.stroke()}c.restore()}
 function hover(c,x,y,w,h,col){rect(c,x,y,w,h,col+'21',col+'75',5)}
 function pointer(c,x,y,alpha=1){
   c.save();c.globalAlpha*=alpha;c.translate(x,y);c.beginPath();c.moveTo(0,0);c.lineTo(3,21);c.lineTo(8,16);c.lineTo(13,25);c.lineTo(17,22);c.lineTo(11,14);c.lineTo(20,14);c.closePath();c.fillStyle='#f5f6fa';c.fill();c.strokeStyle='#191b28';c.lineWidth=1.35;c.stroke();c.restore()
 }
 function ripple(c,x,y,a){if(a<0||a>.54)return;let u=ease(a/.54);circle(c,x,y,7+30*u,'#bf8cff',.13*(1-u),'#e9d5ff');c.save();c.globalAlpha*=.75*(1-u);c.beginPath();c.arc(x,y,10+31*u,0,2*Math.PI);c.strokeStyle='#d5a8ff';c.lineWidth=1.5;c.stroke();c.restore()}
 function path(t,t0,t1,a,b){let p=ease((t-t0)/Math.max(.05,t1-t0));return [lerp(a[0],b[0],p),lerp(a[1],b[1],p)]}
 function keys(c,x,y,parts,tag='',ac=MG){
   c.save();const w=parts.reduce((p,s)=>p+Math.max(24,s.length*7.8+15)+6,0)+(tag?tag.length*7.8+18:0)+12;
   rect(c,x,y,w,30,'#191b2bea','#797492',7);let xx=x+6;
   parts.forEach(s=>{const q=Math.max(24,s.length*7.8+15);rect(c,xx,y+5,q,20,'#333447','#9294ae',4);tx(c,xx+7,y+8,s,12,FG,700);xx+=q+6});
   if(tag)tx(c,xx+4,y+8,tag,12,ac,600);c.restore()
 }
 function badge(c,x,y,s,col=GR){
   c.font='600 12px CascadiaCodeLocal,monospace';let w=c.measureText(s).width+14;rect(c,x,y,w,20,'#222736',col+'90',4);tx(c,x+7,y+4,s,12,col,600)
 }
 // Reference launcher: app hover/pointer ring + short keyboard shortcut.
 const APPS=[['F','Firefox','web / live lyrics','#ffb35f'],['N','Neovim','src / '+filename,'#91efaa'],['S','spotify_player','PipeWire / TUI','#3aeca6']];
 function launcher(c,t,ev){
   const A=fade(t,ev.start,ev.end);if(A<=.001)return;
   c.save();c.globalAlpha*=A;let p=ease((t-ev.start)/.20);
   const x=ev.x,y=ev.y+(1-p)*12,w=360,h=158;rect(c,x-6,y-6,w+12,h+12,'#20203577',MG+'56',12);rect(c,x,y,w,h,'#171a28ed','#8171aa',8);
   tx(c,x+12,y+10,'⌕  '+ev.query.slice(0,Math.max(0,Math.min(ev.query.length,Math.floor((t-ev.start-.06)*25)))),15,FG,600);c.fillStyle='#4d4664';c.fillRect(x+7,y+35,w-14,1);
   for(let i=0;i<3;i++){
      let rowY=y+43+i*34,sel=i===ev.target&&t>=ev.start+.17;
      if(sel)hover(c,x+7,rowY-2,w-14,31,MG);
      rect(c,x+15,rowY+2,21,21,APPS[i][3]+'22',APPS[i][3]+'70',6);tx(c,x+21,rowY+4,APPS[i][0],14,APPS[i][3],700);
      tx(c,x+45,rowY+1,APPS[i][1],15,sel?FG:'#b3b6ca',600);tx(c,x+45,rowY+18,APPS[i][2],10,D);
      if(sel)tx(c,x+w-47,rowY+5,'Enter',11,'#dcbaef');
   }
   keys(c,x,y-36,['Super','D'],'launcher',MG);
   let target=[x+190,y+43+ev.target*34+12],m=path(t,ev.start+.17,ev.click-.045,[x+w+12,y+h-8],target);
   ripple(c,target[0],target[1],t-ev.click);pointer(c,m[0],m[1]);c.restore()
 }
 function listPopup(c,t,ev){
   let a=fade(t,ev.start,ev.end,.14,.19);if(a<=.001)return;
   c.save();c.globalAlpha*=a;let y=ev.y+(1-ease((t-ev.start)/.16))*8,x=ev.x,w=ev.w||318,h=ev.items.length*29+38;
   rect(c,x-5,y-4,w+10,h+8,'#15172075',CY+'30',8);rect(c,x,y,w,h,'#151925f5','#526784',6);
   tx(c,x+10,y+7,ev.title||'nvim-cmp',12,D,600);c.fillStyle='#343c55';c.fillRect(x+5,y+25,w-10,1);
   let selected=t<ev.moveAt?0:ev.target;
   for(let j=0;j<ev.items.length;j++){
      let yy=y+29+j*29,sel=j===selected;
      if(sel){rect(c,x+5,yy,w-10,26,'#204c6c','#5dbbe0',3)}
      let [left,detail,ac]=ev.items[j];tx(c,x+13,yy+5,'ƒ',14,ac,700);tx(c,x+35,yy+4,left,15,sel?FG:ac,600);c.font='500 11px CascadiaCodeLocal';const tw=c.measureText(detail).width;tx(c,x+w-tw-12,yy+8,detail,11,sel?'#cbe8f4':D)
   }
   const tp=[x+57,y+42+ev.target*29],m=path(t,ev.start+.17,ev.accept-.12,[x+w-12,y+6],tp);
   if(ev.pointer!==false){pointer(c,m[0],m[1]);ripple(c,tp[0],tp[1],t-ev.accept)}
   const tab=fade(t,ev.accept-.25,ev.accept+.18,.08,.14);if(tab>.001){c.save();c.globalAlpha*=tab;keys(c,x+w-110,y+h+6,['Tab'],'accept',GR);c.restore()}
   c.restore()
 }
 function toolTip(c,t,e,caret){
   if(!e)return;const a=fade(t,e.start,e.end,.13,.18);if(a<=0)return;
   c.save();c.globalAlpha*=a;const x=clip(caret.x-165,85,385),y=clip(caret.y-170,300,480),w=365,h=68;
   rect(c,x,y,w,h,'#121c25ef','#71caaa',6);tx(c,x+12,y+8,'memory:  string',16,GR,700);
   tx(c,x+12,y+30,'Timeline.current()  →  Cue',13,'#b8c8e1');tx(c,x+12,y+49,'tsserver  ·  type information',11,D);
   const m=path(t,e.start,e.start+span(e)*.42,[x+w+40,y+60],[x+70,y+55]);pointer(c,m[0],m[1]);c.restore()
 }
 function status(c,t,sc){
   const y=sc===2?1150:770;const select=active(t,sc===2?E.selection:E.finalSelection);
   const mode=select?'VISUAL':'INSERT',ac=select?Y:GR;
   rect(c,47,y,744,36,skin('#0b172a','#181b27'),null,0);rect(c,48,y+1,89,34,ac,null,2);tx(c,59,y+9,mode,14,'#1c2330',700);
   rect(c,139,y+2,116,31,'#293142',null,0);tx(c,151,y+9,'git main',13,'#88e6b8',600);
   tx(c,269,y+9,'✓  '+filename.slice(0,21),13,'#b9d9f5',600);tx(c,431,y+9,'0 errors',13,GR,600);
   const p=Math.max(0,CUES.glyphRows.findLastIndex(r=>r.start<=t));const r=CUES.glyphRows[p],chars=r.words.reduce((n,w)=>n+w.reveal.filter(v=>t>=v).length,0);
   tx(c,576,y+9,'TS  '+String(p+6).padStart(2,'0')+':'+String(chars).padStart(2,'0')+'  UTF-8',12,D);
   c.fillStyle=ac;c.fillRect(47,y+35,744,1.6)
 }
 function staticCode(c,sc){
   const bodyTop=sc===2?213:202,bodyBottom=sc===2?1000:761;
   c.fillStyle=skin('#111b2c','#262734');c.fillRect(47,bodyTop,744,bodyBottom-bodyTop);
   c.fillStyle=skin('#0b1627','#202330');c.fillRect(47,bodyTop,64,bodyBottom-bodyTop);
   c.fillStyle=skin('#213e62','#394052');c.fillRect(109,bodyTop,1,bodyBottom-bodyTop);
   c.fillStyle=skin('#20334a','#30394d');c.fillRect(124,bodyTop+15,1,bodyBottom-bodyTop-30);c.fillRect(143,bodyTop+15,1,bodyBottom-bodyTop-30);
   const header=sc===2?[
     [[ 'import ',kw],['{ Timeline, type Cue } ',FG],['from ',kw],["'./lyrics';",str]],
     [['import ',kw],['{ pipewire } ',FG],['from ',kw],["'@arch/audio';",str]],
     [['const ',kw],['bpm',fn],[' = ',pun],[meta.bpm===null?'Timeline.tempo':String(meta.bpm),Y],[';',pun]],
     [['export async function ',kw],[meta.identifier,fn],['(cue: ',pun],['string',tp],[') {',pun]],
     [['  const ',kw],['signal',fn],[' = await ',kw],['pipewire.sync',fn],['(bpm);',pun]],
     [['  const ',kw],['emit',fn],[' = signal.append;',FG]],
     [['  const ',kw],['fade',fn],[' = signal.fadeOut;',FG]],
     [['  // streamed lyric timeline',D]]
   ]:[
     [['export async function ',kw],['chorus',fn],['(cue: ',pun],['string',tp],[') {',pun]],
     [['  const ',kw],['emit',fn],[' = signal.append;',FG]],
     [['  const ',kw],['fade',fn],[' = signal.fadeOut;',FG]]
   ];
   const start=sc===2?234:225,step=sc===2?38:41,sz=sc===2?17.3:18;
   header.forEach((parts,i)=>{let y=start+i*step;tx(c,72,y+1,String(i+1).padStart(2,'0'),15,D);rich(c,126,y,parts,sz)});
   
   if(sc===2){
     rich(c,126,814,[['  await ',kw],['signal.commit',fn],['();',pun]],19);
     rich(c,126,854,[['  return ',kw],['signal',fn],[';',pun]],19);rich(c,126,893,[['}',pun]],19);
     tx(c,71,815,'13',15,D);tx(c,71,855,'14',15,D);tx(c,71,895,'15',15,D)
   }else{rich(c,126,695,[['  return ',kw],['signal',fn],[';',pun]],18);rich(c,126,733,[['}',pun]],18);}
   // Thin scrollbar/minimap, row/column ticks and subtle git sign gutter.
   c.fillStyle=skin('#101f37','#1b202a');c.fillRect(760,bodyTop+12,23,bodyBottom-bodyTop-25);
   for(let k=0;k<22;k++){c.fillStyle=k%4===0?fn:k%4===1?kw:k%4===2?tp:D;c.globalAlpha=.32;c.fillRect(763,bodyTop+17+k*12,5+(k*7%13),2.0)}
   c.globalAlpha=1;
   c.fillStyle=GR;c.fillRect(48,bodyTop+70,2.2,34);c.fillRect(48,bodyTop+156,2.2,22);c.fillStyle=Y;c.fillRect(48,bodyTop+220,2.2,18);
   if(sc===2){rect(c,54,1008,737,119,'#20242f','#56566a',6);tx(c,67,1019,'DIAGNOSTICS   ·   tsserver / '+filename,13,CY,600);tx(c,70,1051,'✓  Cue timeline aligned with PipeWire',15,GR);tx(c,70,1080,'ⓘ  No TypeScript diagnostics',14,'#96a6bc');}
 }
 function codeBase(c,t,sc){
   if(sc!==2&&sc!==3)return;
   if(!codeCache[sc]){const cv=createCanvas(836,1310),cc=cv.getContext('2d');staticCode(cc,sc);codeCache[sc]=cv}
   c.drawImage(codeCache[sc],0,0);
   c.fillStyle='#697190';c.fillRect(780,(sc===2?213:202)+120+clip((t-CUES.cuts[2])/Math.max(.1,CUES.cuts[3]-CUES.cuts[2]))*55,3,44);
   status(c,t,sc);
 }
 // Selection is anchored to a completed real lyric row, not a fixed pixel.
 function under(c,t,sc,info){
   const e=sc===2?E.selection:sc===3?E.finalSelection:null;
   if(!active(t,e))return;const g=info.geometry(e.row);if(!g)return;
   c.save();const a=fade(t,e.start,e.end,.09,.13),p=ease((t-e.start)/Math.max(.09,span(e)*.55));c.globalAlpha*=a;
   rect(c,g.x,g.y-2,Math.max(3,(g.end-g.x)*p),g.height,sc===2?'#c8c2ff46':'#eadd9a3d',sc===2?'#d0b8f5bb':'#ffdf9bbc',3);c.restore()
 }
 function over(c,t,sc,info){
   const cr=info.caret,px=clip(cr.x-130,91,410);
   const showPopup=(e,items,title)=>{if(e)listPopup(c,t,{...e,x:px,y:clip(cr.y+45,639,758),w:322,title,target:1,pointer:true,items})}
   const showLauncher=(e,query,target)=>{if(e)launcher(c,t,{...e,x:clip(cr.x-175,90,430),y:clip(cr.y-230,330,440),query,target})}
   const showSelection=(e)=>{if(!active(t,e))return;const g=info.geometry(e.row);if(!g)return;c.save();c.globalAlpha*=fade(t,e.start,e.end,.10,.14);
      const pp=path(t,e.start,e.start+span(e)*.70,[g.x,g.y+5],[g.end,g.y+5]);pointer(c,pp[0],pp[1]);
      const finish=t>e.start+span(e)*.78;keys(c,clip(g.x+110,110,440),clip(g.y+g.height+66,450,755),[finish?(sc===3?':w':'Esc'):'v'],finish?(sc===3?'saved':'INSERT'):'VISUAL',Y);c.restore()}
   if(sc===0){
     const e=E.focus,a=e?fade(t,e.start,e.end):0;
     if(a>.001){c.save();c.globalAlpha*=a;hover(c,311,32,70,30,MG);const pp=path(t,e.start,e.click,[410,89],[345,45]);ripple(c,345,45,t-e.click);pointer(c,pp[0],pp[1]);keys(c,214,452,['Super','Return'],'kitty',MG);c.restore()}
     if(active(t,E.launch0)){showLauncher(E.launch0,'firefox',0);return}
     if(a>.001)return;
     if(active(t,E.terminalCompletion)){showPopup(E.terminalCompletion,[['hold()','timeline',CY],['sync()','pipewire',GR],['nextCue()','lyrics',Y]],'lyricctl · completion');return}
     if(active(t,E.cueBadge)){c.save();c.globalAlpha*=fade(t,E.cueBadge.start,E.cueBadge.end);badge(c,clip(cr.x+26,250,640),cr.y+27,'cue synced',GR);c.restore()}
     showLauncher(E.launch0,'firefox',0);
   }else if(sc===1){showLauncher(E.launch1,'nvim',1)}
   else if(sc===2){
     if(active(t,E.launch2)){showLauncher(E.launch2,'spotify',2);return}
     if(active(t,E.selection)){showSelection(E.selection);return}
     if(active(t,E.editorCompletion)){showPopup(E.editorCompletion,[['hold','(cue): void',CY],['emit','(line): Promise<void>',GR],['commit','(signal): Promise',MG]],'LSP completion  ·  tsserver');return}
     if(active(t,E.tooltip)){toolTip(c,t,E.tooltip,cr);return}
     if(active(t,E.diagnostic)){c.save();c.globalAlpha*=fade(t,E.diagnostic.start,E.diagnostic.end,.08,.2);tx(c,clip(cr.x-150,105,400),clip(cr.y+125,740,790),'emit(line: string): Promise<void>',15,'#8ba7bf');badge(c,clip(cr.x+65,490,665),clip(cr.y+150,780,820),'LSP ready',GR);c.restore()}
     showSelection(E.selection);showLauncher(E.launch2,'spotify',2);
   }else showSelection(E.finalSelection)
 }
 return {codeBase,under,over};
}
