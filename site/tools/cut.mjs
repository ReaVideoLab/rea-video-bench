// Offline only. Public use covers these short commentary windows, never full inputs.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync, mkdirSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';

process.chdir(fileURLToPath(new URL('../..', import.meta.url)));
const read = file => JSON.parse(readFileSync(file,'utf8'));
const scenes = read('site/data/scenes.json');
const videos = read('site/data/results.json').videos;
const output = 'site/excerpts/';
mkdirSync(output,{recursive:true});
const ffmpeg = (...args) => execFileSync('ffmpeg',['-loglevel','error','-nostdin','-y',...args.map(String)]);
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');
// `node site/tools/cut.mjs <id>...` recuts only those clips and keeps the other files and hashes.
const only = process.argv.slice(2);
assert.ok(only.every(id=>Object.hasOwn(scenes,id)),'Unknown clip id');
const records = only.length ? read('site/data/excerpts.json') : {};
for (const [id, scene] of Object.entries(scenes)) {
  if (only.length && !only.includes(id)) continue;
  assert.match(id,/^[a-z0-9_]+$/);
  const v = videos.find(item=>item.id===id);
  const {window:[start,end],frames} = scene;
  const duration = +(end-start).toFixed(3);
  assert.ok(start>=0 && end<=v.duration && duration>0 && duration<=5);
  assert.ok(frames.every(t=>t>=start && t<end));
  const base = output+id;
  const movie = base+'.mp4';
  console.log(id,start,end);
  ffmpeg('-ss',start,'-i','media/eval/'+id+'.mp4','-t',duration,
    '-map','0:v:0','-map','0:a:0','-map_metadata','-1','-map_chapters','-1',
    '-vf',"scale='min(1280,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
    '-r',v.fps,'-c:v','libx264','-crf',21,'-pix_fmt','yuv420p','-preset','fast','-threads',4,
    '-g',Math.round(v.fps/2),'-c:a','aac','-b:a','112k','-movflags','+faststart',movie);
  // Extract frames from the exported window only. Select by frame number to avoid
  // rounding e.g. 13.7667 up to the next frame on a 30 fps timebase.
  const hashes = {mp4:sha(movie)};
  for(const [j,t] of frames.entries()){
    const suffix=j?'b.webp':'a.webp';
    const frame=Math.round((t-start)*v.fps);
    ffmpeg('-i',movie,'-vf','select=eq(n\\,'+frame+')','-frames:v',1,'-c:v','libwebp','-quality',84,base+'.'+suffix);
    hashes[suffix]=sha(base+'.'+suffix);
  }
  const audio = ffmpeg('-i',movie,'-vn','-ac',1,'-ar',8000,'-f','s16le','pipe:1');
  const peaks = Array(180).fill(0);
  for(let i=0;i<audio.length;i+=2){
    const bin = Math.floor(i*peaks.length/audio.length);
    peaks[bin] = Math.max(peaks[bin],Math.abs(audio.readInt16LE(i)));
  }
  const peak = Math.max(...peaks,1);
  records[id]={window:scene.window,frames,hashes,peaks:peaks.map(p=>Math.round(100*p/peak))};
}
writeFileSync('site/data/excerpts.json',JSON.stringify(records,null,0)+'\n');
