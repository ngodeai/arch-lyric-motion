import fs from 'node:fs';
import {createRequire} from 'node:module';
import {createArchShell} from './arch-shell.js';
const require=createRequire(import.meta.url)
const {createCanvas,GlobalFonts,loadImage}=require('@napi-rs/canvas');
GlobalFonts.registerFromPath('assets/CascadiaCode.ttf','CascadiaCodeLocal');
GlobalFonts.registerFromPath('assets/SpaceGrotesk_700Bold.ttf','Grotesk');
const cues=JSON.parse(fs.readFileSync('assets/arch-timeline.json'));
const env=JSON.parse(fs.readFileSync('assets/audio_features.json'));
const imgs=await Promise.all([0,1,2,3].map(i=>loadImage('assets/desktop'+i+'.png')));
const sh=createArchShell(imgs,cues,env,createCanvas);
const c=createCanvas(836,1310).getContext('2d');
const n=JSON.parse(fs.readFileSync('camera-base.json')).roll.length;
let rows=[];
for(let i=0;i<n;i++){
 let t=i/120+1/240; rows.push([0,1,2,3].map(sc=>sh.track(c,t,sc)));
}
fs.writeFileSync('caret-120hz.json',JSON.stringify(rows));
