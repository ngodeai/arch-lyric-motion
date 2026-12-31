import fs from 'node:fs'
import {createRequire} from 'node:module'
import {createArchShell} from './arch-shell.js'
const require=createRequire(import.meta.url)
const {createCanvas, GlobalFonts, loadImage}=require('@napi-rs/canvas');
GlobalFonts.registerFromPath('assets/CascadiaCode.ttf','CascadiaCodeLocal');
GlobalFonts.registerFromPath('assets/SpaceGrotesk_700Bold.ttf','Grotesk');
let images=await Promise.all([0,1,2,3].map(i=>loadImage('assets/desktop'+i+'.png')));
let cues=JSON.parse(fs.readFileSync('assets/arch-timeline.json'));
let env=JSON.parse(fs.readFileSync('assets/audio_features.json'));
const sh=createArchShell(images,cues,env,createCanvas);
const canvas=createCanvas(836,1310),c=canvas.getContext('2d');
let fps=+(process.env.FPS||60),start=+(process.env.START_FRAME||0),count=+(process.env.FRAME_COUNT||Math.ceil(cues.duration*fps));
for(let i=0;i<count;i++){
 let t=(start+i)/fps+1/240;
 c.save();sh.draw(c,t);c.restore();
 let raw=canvas.data();
 if(!process.stdout.write(raw))await new Promise(r=>process.stdout.once('drain',r));
}
