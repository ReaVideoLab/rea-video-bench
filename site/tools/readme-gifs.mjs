// Produce silent, 1/3-speed README comparisons from the public clips and their timelines.
import {readFileSync, mkdtempSync, rmSync, statSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const read=path=>JSON.parse(readFileSync(path,'utf8'));
const {videos}=read('site/data/results.json');
const scenes=read('site/data/scenes.json');
const peaks=read('site/data/excerpts.json');
const tones=['#eef2f9','#86afff','#59dcbb','#ff9e72'];
const lime='#bbf86a', grey='#a1afc2';
const txt=(x,y,msg,size=18,color='#f2f5f9',weight=500,anchor='start')=>
  `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${anchor}">${msg}</text>`;
const box=(x,y,w,h,fill,r=0,opacity=1)=>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" rx="${r}" opacity="${opacity}"/>`;

function comparison(id,zh){
 const cat=id==='ai_motion_transfer_cat';
 const clip=videos.find(v=>v.id===id);
 const name=(cat?'cat-cuts':'train-sync')+(zh?'-zh':'')+'.gif';
 const {window:[start,end],dim}=scenes[id];
 const first=cat?9.9:3.1, last=first+1.5, offset=Math.round((first-start)*clip.fps);
 assert.ok(first>=start && last<=end && clip.fps===30);
 const rows=clip.docs.map(doc=>doc.lanes[dim].filter(([a,b,label])=>
   first<=a && b<last && (!cat||label==='硬切')));
 const labels=[zh?'合成标答':'Reference','GPT','Gemini','Opus'];
 const left=cat?487:250, x0=left+112, x1=cat?880:816;
 const x=t=>Math.round(x0+(x1-x0)*(t-first)/(last-first));
 const work=mkdtempSync(join(tmpdir(),'reavideo-gif-'));
 const out='docs/assets/'+name;
 const title=cat?(zh?'这段里有几次硬切？':'How many hard cuts?'):(zh?'鼓点比列车早了多久？':'How early is the beat?');
 const category=cat?(zh?'剪辑':'EDITING'):(zh?'视听同步':'AV SYNC');
 const src=cat?(zh?'爬爬兔 · 抖音':'Pa Pa Tu · Douyin'):(zh?'时尚博主 · TikTok':'Fashion creator · TikTok');
 try{
  for(let n=0;n<45;n++){
   const now=first+n/clip.fps, cursor=x(now);
   let s='<svg xmlns="http://www.w3.org/2000/svg" width="960" height="368" font-family="Helvetica Neue, Hiragino Sans GB, sans-serif">';
   s+=box(0,0,960,368,'#101419');
   if(cat){
    s+=txt(24,36,'ReaVideo Bench',19,'#f4f8ff',700);
    s+=txt(456,36,category,15,lime,700,'end');
    s+=txt(24,338,src,16,grey);
    s+=txt(456,338,zh?'1/3 倍速':'1/3 speed',16,grey,500,'end');
   }else{
    s+=txt(left,38,'ReaVideo Bench',19,'#f4f8ff',700)+txt(left+166,38,category,15,lime,700);
    s+=txt(925,38,src,16,grey,500,'end');
   }
   s+=txt(left,cat?58:86,title,cat?30:32,'#f6f8fa',700);
   s+=txt(925,cat?56:84,now.toFixed(2)+' s',22,lime,700,'end');
   const yTop=cat?121:151, dy=cat?50:42;
   const yEnd=yTop+dy*3+30;
   if(!cat){
    const samples=peaks[id].peaks.filter((_,j,all)=>{
     const t=start+j*(end-start)/all.length;
     return t>=first && t<last;
    });
    samples.forEach((p,i)=>{
     const h=Math.max(3,Math.round(3+0.28*p)),pos=x0+i*(x1-x0)/(samples.length-1);
     s+=box(pos-2,120-h/2,4,h,pos<=cursor?lime:'#576170',2);
    });
   }
   if(cat){
    s+=txt(x0,96,first.toFixed(2)+' s',15,grey);
    s+=txt(x1,96,last.toFixed(2)+' s',15,grey,500,'end');
    s+=txt(925,96,zh?'次数':'Cuts',15,grey,500,'end');
   }
   rows.forEach((events,j)=>{
    const y=yTop+j*dy,c=tones[j];
    s+=txt(left,y+21,labels[j],19,c,650);
    s+=box(x0,y,x1-x0,28,'#232b35',5);
    for(let k=1;k<15;k++)s+=box(Math.round(x0+(x1-x0)*k/15),y,1,28,'#38414c');
    for(const [a,b] of events){
     if(!cat)s+=box(x(a),y+7,x(b)-x(a),14,c,1,.45);
     s+=box(x(a)-3,y+3,6,22,c,2,a<=now?1:.65);
     if(!cat)s+=box(x(b)-3,y+3,6,22,c,2,b<=now?1:.65);
    }
    const val=cat?events.length:'+'+Math.round((events[0][1]-events[0][0])*1000)+' ms';
    s+=txt(925,y+21,val,cat?22:19,c,700,'end');
   });
   s+=box(cursor-1,yTop-9,2,yEnd-yTop+15,lime);
   s+=`<path d="M${cursor-6} ${yTop-12} h12 l-6 8 Z" fill="${lime}"/>`;
   s+=box(left,cat?315:323,438+(cat?0:237),1,'#343d47');
   const note=cat?(zh?'每条竖线代表一次硬切。':'Each mark is a reported hard cut.'):(zh?'每条色带从声音开始，到画面变化结束。':'Each bar runs from the sound cue to the visual change.');
   s+=txt(left,cat?344:350,note,17,grey);
   if(!cat)s+=txt(925,350,zh?'1/3 倍速':'1/3 speed',16,grey,500,'end');
   execFileSync('rsvg-convert',['-o',join(work,n+'.png')],{input:s+'</svg>'});
  }
  const video=cat?'crop=808:450:0:314,scale=432:240:flags=lanczos':'scale=208:368:flags=lanczos';
  const graph=`[1:v]trim=start_frame=${offset}:end_frame=${offset+45},setpts=N/(10*TB),${video},setsar=1[clip];[0:v][clip]overlay=${cat?'24:58':'0:0'}:format=rgb:shortest=1,split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle`;
  execFileSync('ffmpeg',['-v','error','-y','-framerate','10','-i',join(work,'%d.png'),'-i','site/excerpts/'+id+'.mp4','-filter_complex',graph,'-loop','0','-final_delay','75',out]);
  console.log(name,statSync(out).size);
 }finally{rmSync(work,{recursive:true,force:true})}
}
for(const zh of [false,true])for(const id of ['ai_motion_transfer_cat','live_transition_outfit'])comparison(id,zh);
