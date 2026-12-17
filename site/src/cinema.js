// Embedded only in the bilingual public build. All clocks use benchmark seconds.
function createCinema(scenes){
 const order=Object.keys(scenes).map(id=>videos.findIndex(sample=>sample.id===id));
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 const art={
  play:'<path fill="currentColor" stroke="none" d="M5 3.9a1 1 0 0 1 1.5-.85l14 8.1a1 1 0 0 1 0 1.7l-14 8.1A1 1 0 0 1 5 20.1Z"/>',
  pause:'<path stroke-width="4" stroke-linecap="butt" d="M8 4v16m8-16v16"/>',
  muted:'<path d="M3 9h4l5-5v16l-5-5H3zM16 9l6 6m0-6-6 6"/>',
  sound:'<path d="M3 9h4l5-5v16l-5-5H3zm13-1a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
  full:'<path d="M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5"/>',
  frames:'<path d="M12 2v20M9 5H3v14h6m6 0h6V5h-6"/>',
  target:'<path d="M12 3v5m0 8v5M3 12h5m8 0h5"/><circle cx="12" cy="12" r="7"/>',
  back:'<path d="m14 6-6 6 6 6"/>', next:'<path d="m10 6 6 6-6 6"/>',
  repeat:'<path d="M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4m14-1v2a3 3 0 0 1-3 3H3"/>',
  grid:'<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
  skipBack:'<path d="M5 4v16M19 5v14L8 12z"/>', skipNext:'<path d="M19 4v16M5 5v14l11-7z"/>',
  film:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M8 4v5m8-5v5"/>'
 };
 const icon=id=>`<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.85" fill="none" stroke-linecap="round" stroke-linejoin="round">${art[id]}</svg>`;
 const control=(id,name,label)=>`<button type="button" id="${id}" aria-label="${label}" title="${label}">${icon(name)}</button>`;
 const pad=n=>String(n).padStart(2,'0');
 const src=(sample,suffix)=>'excerpts/'+sample.id+'.'+suffix;
 const poster=sample=>src(sample,(scenes[sample.id].cover||'b')+'.webp');
 const thumbnail=sample=>`<img loading="lazy" alt="" src="${poster(sample)}">`;
 const home=document.createElement('section');
 home.id='cinema';
 home.innerHTML=`<div class="feature">
   <div id="screenSlot"></div>
   <div class="critique" aria-live="polite"></div>
  </div>
  <div class="libraryBar">
    <h2>精选片段 <span id="counter"></span></h2>
    <div><button id="allScenes" aria-controls="strip" aria-expanded="false">${icon('grid')}<span>展开全部片段</span></button>${control('prevScene','back','上个案例')}${control('nextScene','next','下个案例')}</div>
  </div>
  <div id="strip" aria-label="精选片段">${order.map(i=>{
    const sample=videos[i], s=scenes[sample.id];
    return `<a href="#reel/${i}" data-scene="${i}"><div>${thumbnail(sample)}<span>${(s.window[1]-s.window[0]).toFixed(1)} s</span></div>
     <b>${sample.title}</b><small>${dims[s.dim]}</small></a>`;
  }).join('')}</div>`;
 report.before(home);
 $('.feature').after($('#detail'));
 $('#goClip').remove();
 $('#detail .split').hidden=true;
 const scores=$('#tabs').closest('.panel');
 scores.id='scorePanel';
 const grid=$('#allScenes');
 grid.onclick=()=>{
  const expanded=strip.classList.toggle('expandedGrid');
  grid.setAttribute('aria-expanded',String(expanded));
  grid.querySelector('span').textContent=expanded?'收起片段列表':'展开全部片段';
  if(!expanded)scrollToClip();
 };
 const screen=document.createElement('div');
 screen.id='screen';
 screen.innerHTML=`<div class="monitor">
   <video id="excerpt" muted playsinline loop preload="metadata"></video>
   <div class="wipeView" hidden>
    <img alt="前帧"><img alt="后帧"><i><b>‹ ›</b></i><time></time><time></time>
    <input type="range" min="0" max="100" value="50" aria-label="拖动对照两帧">
   </div>
   <div class="overlay"><span class="filmTitle"></span><button id="compareFrames" aria-pressed="false"></button></div>
   <div id="offscreen" hidden><p></p><button>回到点评片段</button></div>
   <div id="clipError" hidden>短片加载失败，仍可拖动对照两帧。</div>
   <div class="transport">
    ${control('playScene','play','播放片段')}${control('soundScene','muted','打开原声')}
    <time id="clockScene"></time>
    <span class="step">${control('oneBack','skipBack','后退一帧')}${control('oneNext','skipNext','前进一帧')}</span>
    <button id="speedScene" title="切换速度">1×</button>
    ${control('expandScene','full','全屏播放')}
   </div>
  </div>
  <div class="scrub">
   <div class="labels"></div>
   <div class="tracks">
    <div class="peaks" aria-hidden="true"></div>
    <div class="stripes"></div>
    <div class="loopRange" hidden></div><div class="focusLine"></div><div class="needle"></div>
    <input id="scrubber" aria-label="定位到片段时间" type="range" step="0.001">
   </div>
  </div>
  <div id="markerInfo" hidden></div>`;
 $('#screenSlot').append(screen);
 const film=$('#excerpt'), strip=$('#strip'), slider=$('#scrubber');
 const markerInfo=$('#markerInfo');
 const compare=$('.wipeView'), wipe=compare.querySelector('input');
 const nav=$('nav');
 const homeLink=document.createElement('a');
 homeLink.textContent='片段点评';homeLink.href='#reel/'+order[0];nav.prepend(homeLink);
 $('.logo').href=homeLink.href;
 const guideLink=nav.children[1];
 let remembered=order[0];
 function restore(n){
  if(order.includes(n)){remembered=n;homeLink.href='#reel/'+n}
 }
 const gif=$('#annotationGif');
 const fold=document.createElement('details');
 fold.className='fold';
 fold.innerHTML='<summary>动作与剪辑标注动图</summary>';
 fold.append(gif);$('#tracks').after(fold);
 colors.splice(0,4,'#dde2eb','#83aaff','#58dfb9','#ffa273');
 series.splice(0,3,...colors.slice(1));scoreInk.splice(0,3,...series);
 heatScale.splice(0,5,'#814635','#2a3041','#304966','#386c88','#85dac8');
 groupColors.splice(0,5,...['#a7c4ff','#c5adff','#7ee1d1','#ffc394','#f1bade']);
 groupFills.splice(0,5,...['#1d2a40','#302541','#162f31','#35291e','#382538']);
 let i,sample,scene,start,end,dim,detail=false,frame=0,queued=null,visible=false;
 let wantsPlay=false,rate=reduce.matches?1:0.5;
 let preserve=false,focus=null;
 const loopRange=$('.loopRange');
 const at=t=>100*(t-start)/(end-start)+'%';

 function showChoice(){
  const [lead,accent,body,reference,...claims]=scene.copy;
  const stamp=f(scene.at)+' s';
  const freeze=`<button id="freeze" title="停在分歧点">${icon('target')}${stamp}</button>`;
  // Only timestamps inside this excerpt are interactive. Quantities such as 0.16 s are durations.
  const text=body.replace(/\d+\.\d{2,3}/g,n=>+n>=start && +n<end && +n>=1?
   `<button class="inlineTime" data-time="${n}">${n}</button>`:n);
  const critique=$('.critique');
  critique.innerHTML=`
   <div class="kicker"><span>${dims[scene.dim]}</span><i></i><span>${sample.group}</span>${detail?freeze:''}</div>
   <h2>${lead}<br><em>${accent}</em></h2>
   <button type="button" id="toFeature" hidden>${icon('back')}回到点评维度</button>
   <p class="analysisText">${text}</p>
   <div class="cueBar" role="group" aria-label="定位关键帧">
    ${scene.frames.map((t,j)=>`<button class="cue" data-frame="${j}">
     <img src="${src(sample,j?'b.webp':'a.webp')}" alt="">
     <span><time>${j?'B':'A'} · ${f(t)} s</time><b>${scene.cues[j]}</b></span></button>`).join('')}
    <button id="loopFocus" aria-pressed="false">${icon('repeat')}<span>循环关键段</span></button>
   </div>
   ${detail?'':`<div class="judgments">
    <div class="recordHead">${freeze}<span>合成标答 · ${reference}</span><small>全片维度分</small></div>
    ${short.map((model,j)=>{
      const score=sample.scores[j][scene.dim];
      return `<div class="record" style="--tone:${colors[j+1]}">
       <strong>${dot(j)}${model}</strong><span>${claims[j]}</span>
       <div class="value"><i><u style="width:${score}%"></u></i><b>${f(score)}</b></div>
      </div>`
    }).join('')}
   </div>`}
   <div class="caseFoot">${typeof usesPage!=="undefined"&&usesPage?`<a class="sheetLink" href="${usesPage.sheetLink(i)}">看整条分镜表 →</a>`:''}<a class="fullReport" href="${detail?'#reel/'+i:'#video/'+i+'/'+scene.dim}" aria-expanded="${detail}" aria-controls="scorePanel detail">${detail?'收起九维明细':'展开九维明细'} ${icon('next')}</a>
    <span>${sample.page.startsWith('https://')?`<a href="${sample.page}" rel="noopener noreferrer" target="_blank">${sample.attribution} ↗</a>`:sample.attribution}</span>
   </div>`;
  $('.caseFoot').before(scores);
  scores.hidden=!detail;
  $('#freeze').onclick=()=>seek(scene.at);
  $('#toFeature').onclick=()=>$('#tabs tr[data-dim="'+scene.dim+'"] button').click();
  for(const b of critique.querySelectorAll('.inlineTime'))b.onclick=()=>seek(+b.dataset.time);
  for(const b of critique.querySelectorAll('.cue')){
   b.onclick=()=>{
    const t=scene.frames[+b.dataset.frame];
    // Move a fraction of a frame inside the decoded frame, avoiding fractional fps rounding.
    const frame=Math.round((t-start)*sample.fps);
    seek(start+(frame+.05)/sample.fps);
   };
  }
  $('#loopFocus').onclick=()=>{
   if(focus){setLoop(null);return}
   const lo=Math.max(start,scene.frames[0]-.45);
   const hi=Math.min(end,scene.frames[1]+.65);
   seek(lo);setLoop([lo,hi]);play();
  };
  setLoop(focus);
  $('#counter').textContent=pad(order.indexOf(i)+1)+' / '+order.length;
  strip.querySelectorAll('a').forEach(a=>{
    const active=+a.dataset.scene===i;
    if(active)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');
  });
  scrollToClip();
 }
 function scrollToClip(){
  const chosen=strip.querySelector('[aria-current]');
  if(!chosen||strip.classList.contains('expandedGrid'))return;
  const x=chosen.offsetLeft-strip.scrollLeft;
  if(x<0 || x+chosen.offsetWidth>strip.clientWidth){
   strip.scrollTo({left:chosen.offsetLeft,behavior:reduce.matches?'instant':'smooth'});
  }
 }
 function step(delta){
  location.hash='reel/'+order[(order.indexOf(i)+delta+order.length)%order.length];
 }
 $('#prevScene').onclick=()=>step(-1);
 $('#nextScene').onclick=()=>step(1);

 // The scrubber spans all lanes. Resolve the event on the lane being inspected
 // in source time, with a few pixels of leeway for instantaneous cuts.
 function inspectMarker(event){
  const box=slider.getBoundingClientRect();
  const time=start+(end-start)*(event.clientX-box.left)/box.width;
  const margin=4*(end-start)/box.width;
  const row=[...screen.querySelectorAll('.stripe')].findIndex(el=>{
   const {top,bottom}=el.getBoundingClientRect();
   return top-1<=event.clientY && event.clientY<=bottom+1;
  });
  if(row<0){markerInfo.hidden=true;return}
  const items=sample.docs[row].lanes[dim].filter(([a,b])=>
   a<end && b>=start && time>=a-margin && time<=b+margin);
  markerInfo.hidden=!items.length;
  if(markerInfo.hidden)return;
  markerInfo.style.setProperty('--tone',colors[row]);
  markerInfo.replaceChildren();
  node('strong',row?short[row-1]:'合成标答',markerInfo);
  for(const [a,b,title] of items){
   node('span',title,markerInfo);
   node('time',(a===b?a.toFixed(3):a.toFixed(3)+' – '+b.toFixed(3))+' s',markerInfo);
  }
 }
 slider.onpointermove=slider.onpointerdown=inspectMarker;
 slider.onpointerleave=slider.onpointercancel=()=>{markerInfo.hidden=true};
 function drawTracks(){
  markerInfo.hidden=true;
  $('.labels').innerHTML=`<span>${dims[dim]}</span>`+
    ['合成标答',...short].map((name,j)=>`<span style="--tone:${colors[j]}">${name}</span>`).join('');
  $('.stripes').innerHTML=sample.docs.map((doc,j)=>{
   const items=doc.lanes[dim].filter(([a,b])=>a<end && b>=start);
   return `<div class="stripe" style="--tone:${colors[j]}">${items.map(([a,b])=>
    `<i style="left:${at(Math.max(start,a))};right:${100*(end-Math.min(b,end))/(end-start)}%"></i>`
   ).join('')}</div>`;
  }).join('');
  $('.focusLine').style.left=at(scene.at);
  $('.focusLine').hidden=dim!==scene.dim;
 }
 function setLoop(bounds){
  focus=bounds;
  const toggle=$('#loopFocus');
  toggle.setAttribute('aria-pressed',String(!!bounds));
  toggle.querySelector('span').textContent=bounds?'退出循环':'循环关键段';
  film.loop=!bounds;
  loopRange.hidden=!bounds;
  if(bounds){
   const [a,b]=bounds;
   loopRange.style.left=at(a);
   loopRange.style.width=100*(b-a)/(end-start)+'%';
   toggle.title='关键段 · '+f(a)+' – '+f(b)+' s';
  }else toggle.removeAttribute('title');
 }
 film.onended=()=>{
  if(focus&&wantsPlay){film.currentTime=focus[0]-start;play()}
 };
 function paint(t){
  const fraction=Math.max(0,Math.min(1,(t-start)/(end-start)));
  $('#clockScene').textContent=f(t)+' / '+f(end)+' s';
  screen.style.setProperty('--head',100*fraction+'%');
  slider.value=t;
  slider.setAttribute('aria-valuetext',f(t)+' s');
  if(detail){pending=[t,false];update()}
 }
 function tickScene(){
  if(film.paused||!visible)return;
  let t=start+film.currentTime;
  if(focus && (t>=focus[1]||t<focus[0]-.01) && !film.seeking){
   film.currentTime=focus[0]-start;t=focus[0];
  }
  paint(t);
  frame=requestAnimationFrame(tickScene);
 }
 function setControl(id,art,label){
  const b=$(id);b.innerHTML=icon(art);b.title=label;b.setAttribute('aria-label',label);
 }
 function play(){
  wantsPlay=true;
  if(!visible || document.hidden)return;
  film.play().catch(error=>{
   if(error.name!=='AbortError' && film.paused){wantsPlay=false;showPaused()}
  });
 }
 function pause(){
  wantsPlay=false;film.pause();
 }
 function showPaused(){
  setControl('#playScene','play','播放片段');
  screen.classList.add('paused');
  cancelAnimationFrame(frame);
 }
 film.onplay=()=>{
  screen.classList.remove('paused');
  setControl('#playScene','pause','暂停片段');
  cancelAnimationFrame(frame);tickScene()
 };
 film.onpause=showPaused;
 film.onerror=()=>{$('#clipError').hidden=false;pause()};
 film.onloadedmetadata=()=>{
  film.playbackRate=rate;
  if(queued!=null){film.currentTime=queued;queued=null}
 };
 function syncVisibility(){
  if(!visible||document.hidden)film.pause();
  else if(wantsPlay)play();
 }
 new IntersectionObserver(([entry])=>{
  visible=entry.isIntersecting;syncVisibility()
 },{threshold:0}).observe(screen);
 document.addEventListener('visibilitychange',syncVisibility);
 reduce.addEventListener('change',()=>{if(reduce.matches)pause()});

 function seek(t){
  pause();split(false);setLoop(null);
  const outside=t<start||t>=end;
  $('#offscreen').hidden=!outside;
  if(outside){
   $('#offscreen p').textContent=f(t)+' s · 超出点评片段范围';
   if(detail){pending=[t,false];update()}
   return;
  }
  if(film.readyState){queued=null;film.currentTime=t-start}
  else queued=t-start;
  paint(t);
 }
 function reset(){
  seek(scene.at);
 }
 $('#offscreen button').onclick=reset;
 slider.oninput=()=>seek(Math.min(end-.001,+slider.value));
 function toggle(){
  if(!film.paused){pause();return}
  if(!$('#offscreen').hidden)reset();
  split(false);play();
 }
 $('#playScene').onclick=toggle;film.onclick=toggle;
 function audioControl(){
  if(film.muted)setControl('#soundScene','muted','打开原声');
  else setControl('#soundScene','sound','关闭原声');
 }
 $('#soundScene').onclick=()=>{film.muted=!film.muted;audioControl()};
 $('#speedScene').onclick=()=>{
  rate=rate===1?.25:rate*2;
  film.playbackRate=rate;
  $('#speedScene').textContent=rate+'×';
 };
 const byFrame=d=>seek(Math.min(end-.001,Math.max(start,start+(Math.round((+slider.value-start)*sample.fps)+d)/sample.fps)));
 $('#oneBack').onclick=()=>byFrame(-1);
 $('#oneNext').onclick=()=>byFrame(1);
 $('#expandScene').onclick=()=>{
  if(document.fullscreenElement)document.exitFullscreen();
  else if(screen.requestFullscreen)screen.requestFullscreen().catch(()=>film.webkitEnterFullscreen?.());
  else film.webkitEnterFullscreen?.();
 };
 wipe.oninput=()=>compare.style.setProperty('--wipe',wipe.value+'%');
 function split(on){
  if(on){
   pause();$('#offscreen').hidden=true;
   compare.querySelectorAll('img').forEach((el,j)=>el.src=src(sample,j?'b.webp':'a.webp'));
   compare.querySelectorAll('time').forEach((el,j)=>el.textContent=f(scene.frames[j])+' s');
   wipe.value=50;wipe.oninput();
  }
  compare.hidden=!on;
  screen.classList.toggle('comparing',on);
  const b=$('#compareFrames');
  b.setAttribute('aria-pressed',String(on));
  b.innerHTML=on?icon('play')+'回到视频':icon('frames')+'前后帧对比';
 }
 $('#compareFrames').onclick=()=>{
  if(compare.hidden){reset();split(true)}
  else {split(false);play()}
 };

 function open(index,inDetail){
  preserve=i===index && detail!==inDetail && $('#offscreen').hidden && !film.error;
  i=index;sample=videos[i];detail=inDetail;scene=scenes[sample.id];
  dim=scene.dim;[start,end]=scene.window;
  home.classList.toggle('expanded',detail);
  screen.classList.toggle('portrait',sample.portrait);
  restore(i);
  if(!preserve)focus=null;
  showChoice();
  drawTracks();
  if(preserve)return;
  pause();showPaused();
  queued=null;fold.open=false;
  $('#clipError').hidden=true;$('#offscreen').hidden=true;
  slider.min=start;slider.max=end;
  $('.filmTitle').innerHTML=icon('film')+sample.title;
  $('.peaks').innerHTML=scene.peaks.map(h=>`<b style="height:${Math.max(6,Math.sqrt(h)*10)}%"></b>`).join('');
  $('#speedScene').textContent=rate+'×';
  film.muted=true;audioControl();
  film.setAttribute('aria-label',sample.title);
  film.poster=poster(sample);film.src=src(sample,'mp4');
  split(false);
  if(!detail){
   if(reduce.matches)reset();
   else{paint(start);play()}
  }
 }
 function setDimension(k){
  dim=k;drawTracks();
  $('.kicker span').textContent=dims[k];
  $('#freeze').hidden=k!==scene.dim;
  $('#toFeature').hidden=k===scene.dim;
  $('.critique>h2').hidden=k!==scene.dim;
  $('.cueBar').hidden=k!==scene.dim;
  $('.analysisText').hidden=k!==scene.dim;
  if(preserve){
   preserve=false;
   if(k===scene.dim){paint(+slider.value);return}
  }
  const t=sample.picks[dim][0];
  const event=sample.docs.flatMap(d=>d.lanes[dim]).find(([a,b])=>a<end&&b>=start);
  const fallback=event?(Math.max(start,event[0])+Math.min(end,event[1]))/2:scene.at;
  seek(dim===scene.dim?scene.at:t>=start&&t<end?t:fallback);
 }
 function navigate(inDetail,overview,page,arg,atTime){
  home.hidden=overview;
  const active=overview?guideLink:homeLink;
  for(const link of nav.children){
   link.classList.toggle('on',link===active);
   if(link===active)link.setAttribute('aria-current','page');
   else link.removeAttribute('aria-current');
  }
  if(overview){pause();i=undefined;return}
  if(!inDetail){
   const next=page==='reel'&&order.includes(Number(arg))?Number(arg):remembered;
   open(next,false);
   // A shot list can link to a frame inside the published clip, in source seconds.
   const t=Number(atTime);
   if(page==='reel' && next===Number(arg) && atTime && t>=start && t<end)seek(t);
  }
 }
 homeLink.onclick=()=>{if(homeLink.hash===location.hash)window.scrollTo(0,0)};
 guideLink.onclick=()=>{if(guideLink.hash===location.hash)window.scrollTo(0,0)};
 return {open,seek,setDimension,navigate,thumbnail,order,restore,current:()=>remembered,dimension:()=>scene.dim,
  windowFor:index=>scenes[videos[index].id].window};
}
