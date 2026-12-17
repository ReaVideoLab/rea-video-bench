// Public landing: answers "what can AI take apart in my kind of video, and which model".
// Embedded only in the public build. Shot tables come from site/data/breakdowns.json.
function createHome(sheets){
 const abilities=[
  ['edit','分镜和切点','哪里换镜头，用的什么转场'],
  ['production','画面形式','写实、动画还是图文，怎么动，有没有叠加层'],
  ['visual','景别和运镜','远近、构图、镜头怎么动、色调'],
  ['identity','人物和道具','出场的人、物和场景，换装后是不是同一人'],
  ['motion','动作和操作步骤','谁在什么时候做了什么'],
  ['packaging','字幕和花字','标题、字幕、贴纸的位置、样式和动画'],
  ['narrative','故事结构','开场、铺垫、转折和结尾各讲了什么'],
  ['audio','人声和配乐','有没有配乐、人声和音效，何时出现'],
  ['sync','音乐卡点','鼓点和画面变化是否对齐，差几毫秒']
 ];
 const en=document.documentElement.lang==='en', sep=en?'; ':'\uFF1B', list=en?', ':'\u3001';
 const t=(s,o)=>s.replace(/\{(\w+)\}/g,(_,k)=>o[k]);
 const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
 const ability=Object.fromEntries(abilities.map(([k,...rest])=>[k,rest]));
 const uses=[
  {key:'talk',name:'口播、带货和教程',need:'最在意字幕、口播和操作步骤有没有漏。',focus:['packaging','audio','motion'],
   ids:['live_edit_unboxing','mixed_ai_tool_tutorial','ai_live_mix_lipstick','avatar_heygen','live_ai_dub_vlog']},
  {key:'beat',name:'卡点、变装和 MV',need:'最在意切点、转场和踩在哪个鼓点上。',focus:['edit','sync','motion'],
   ids:['live_transition_outfit','ai_single_shot_mv','ai_motion_transfer_cat','film_fan_edit_joker']},
  {key:'story',name:'剧情广告和漫剧',need:'最在意故事怎么铺、镜头怎么分。',focus:['narrative','edit','visual'],
   ids:['ai_story_skydive_ad','still_motion_comic_tts']},
  {key:'anim',name:'动画、三维和科普',need:'最在意画面是什么形式、怎么动。',focus:['production','motion','visual'],
   ids:['anim2d_hair_love','stop_motion_guacamole','cg3d_gear_sim','code_render_esfp']},
  {key:'action',name:'动作挑战和魔术',need:'最在意动作做了几次、先后顺序，和人去了哪里。',focus:['motion','identity','edit'],
   ids:['live_replay_cucumber','live_hidden_cut_mirror']}
 ];
 for(const use of uses)use.videos=use.ids.map(id=>videos.findIndex(v=>v.id===id));
 const scoreNote=(indices,k)=>{
  const n=indices.filter(i=>videos[i].scores.every(s=>s[k]!=null)).length;
  return n===indices.length?'':'<small class="count">'+t('{n} 条计分',{n})+'</small>';
 };
 const tiers=[[90,'高吻合','good'],[75,'需核对','check'],[0,'仅供参考','draft']];
 const tier=score=>tiers.find(([min])=>score>=min);
 const mean=(list,j,k)=>{const vals=list.map(i=>videos[i].scores[j][k]).filter(n=>n!=null);return vals.length?sum(vals)/vals.length:null};
 const chip=score=>{if(score==null)return '<span class="tier none">未计分</span>';const [,label,cls]=tier(score);return `<span class="tier ${cls}"><b>${f(score)}</b>${label}</span>`};
 const leader=(list,k)=>{
  const vals=models.map((m,j)=>mean(list,j,k));
  const order=models.map((m,j)=>j).sort((a,b)=>vals[b]-vals[a]);
  return {vals,best:order[0],second:order[1],gap:vals[order[0]]-vals[order[1]]};
 };

 const board=/*BOARD*/null({abilities,t,esc,count:k=>scoreNote(videos.map((_,i)=>i),k)});
 const page=document.createElement('section');
 page.id='home';page.hidden=true;
 $('#cinema').before(page);
 const nav=$('nav'), link=document.createElement('a');
 link.textContent='榜单';link.href='#home';nav.prepend(link);
 $('.logo').href='#home';

 function poster(i){return cinema.thumbnail(videos[i])}
 function sampleCard(){
  const i=videos.findIndex(v=>v.id==='live_transition_outfit'), sheet=sheets.live_transition_outfit[1];
  return `<a class="sampleCard" href="#use/beat/${i}/1">
   <div class="sampleHead">${poster(i)}<div><small>${t('示例 · GPT 拆「{title}」',{title:videos[i].title})}</small><b>${t('{s} 秒的视频，拆成 {n} 个镜头',{s:Math.round(videos[i].duration),n:sheet.shots.length})}</b></div></div>
   <ol>${sheet.shots.slice(0,2).map(([a,b,size,camera,make,points])=>`<li><time>${f(a)}–${f(b)} s</time>
    <span class="tags">${[size,...camera,...make].filter(Boolean).map(t=>`<i>${t}</i>`).join('')}</span>
    <p>${esc(points.slice(0,4).join(sep))}</p></li>`).join('')}</ol>
   <span class="more">看完整分镜表和三家对比 →</span></a>`;
 }
 function landing(){
  page.innerHTML=`<div class="hero">
   <div><p class="eyebrow">${t('ReaVideo Bench · 首轮试评 · {n} 条视频',{n:videos.length})}</p>
    <h1>把一条视频丢给 AI，<br><em>它能帮你拆出什么？</em></h1>
    <p class="lede">GPT、Gemini 和 Claude Opus 拆解同一批短视频，再逐项和标答比对。先看总榜，再按能力或视频类型，找出适合你的那个。</p>
    <div class="heroActions"><a class="primary" href="#picks">按要做的事选</a><a class="link" href="#uses">按视频类型看</a></div></div>
   ${board.overall()}</div>
  ${board.picks()}
  ${board.strip()}
  ${board.byAbility()}
  <section class="block" id="uses"><div class="blockHead"><div><span class="level">分榜</span><h2>按视频类型看</h2></div><small>每类只有 2 至 5 条，只作参考。≥90 高吻合，75 至不足 90 需核对，&lt;75 仅供参考。</small></div>
   <div class="useGrid">${uses.map(use=>{
    const {vals,best,second,gap}=leader(use.videos,'total');
    return `<a class="useCard" href="#use/${use.key}">
     <div class="posters">${use.videos.map(poster).join('')}</div>
     <h3>${use.name}</h3><p>${use.need}</p>
     <div class="verdict">${gap<2?`<span>${t('{a} 和 {b} 相差不到 2 分',{a:short[best],b:short[second]})}</span>`:`<span>${t('{who} 在这 {n} 条中均分最高',{n:use.videos.length,who:dot(best)+'<b>'+short[best]+'</b>'})}</span>`}<small>${models.map((m,j)=>short[j]+' '+f(vals[j])).join(' · ')}</small></div>
     <div class="focus">${use.focus.map(k=>{const r=leader(use.videos,k);return `<span>${ability[k][0]}<em>${short[r.best]} ${chip(r.vals[r.best])}</em></span>`}).join('')}</div>
     <span class="more">看拆解结果 →</span></a>`}).join('')}</div></section>
  <section class="block how"><div class="blockHead"><h2>分数怎么来的</h2><a class="text" href="#guide">完整数据、热力图和评分方法 →</a></div>
   <div class="howGrid">${sampleCard()}<ol><li><b>同一条视频，同一份提示词。</b>三个模型各自拿到带原声的匿名视频，不能联网，也看不到彼此答案。</li>
   <li><b>先出标答。</b>Claude Fable 5.2 结合抽帧、音频测量逐镜核对原片，写出标答。标答没有经过人工抽查。</li>
   <li><b>逐项对照打分。</b>切点、主体、动作、声音等九项分别和标答比，按权重合成总分。每家每条只跑一次。</li></ol></div></section>`;
  board.enliven(page);
 }

 function detail(use,i,j){
  const v=videos[i], docs=sheets[v.id];
  const {vals,best,second,gap}=leader(use.videos,'total');
  const rest=abilities.map(([k])=>k).filter(k=>!use.focus.includes(k));
  const row=k=>{const r=leader(use.videos,k);return `<tr><td><b>${ability[k][0]}</b>${scoreNote(use.videos,k)}<small>${ability[k][1]}</small></td>${models.map((m,n)=>`<td data-model="${short[n]}" class="${n===r.best?'lead':''}">${chip(r.vals[n])}</td>`).join('')}</tr>`};
  const sheet=docs[j], truth=docs[0];
  const makes=[...new Set(sheet.shots.flatMap(s=>s[4]))];
  const long=sheet.shots.length>12;
  const [question,finding]=caseNotes[v.id];
  const [start,end]=cinema.windowFor(i);
  const first=sheet.shots.findIndex(([a,b])=>a<end && b>start);
  function shotTime(a,b){
   const range=`<time>${f(a)}–${f(b)}</time>`;
   const lo=Math.max(a,start),hi=Math.min(b,end);
   if(hi<=lo)return range;
   const at=+((lo+hi)/2).toFixed(4);
   return `<a class="shotTime" href="#reel/${i}/${at}" title="${t('定位到 {s} 秒',{s:f(at)})}">${range} ↗</a>`;
  }
  // Compare each cell with the reference shot that overlaps it most.
  const ref=(a,b,pick)=>{
   if(!j)return null;
   const best=truth.shots.map(r=>[Math.min(b,r[1])-Math.max(a,r[0]),r]).sort((x,y)=>y[0]-x[0])[0];
   return best&&best[0]>0?pick(best[1]):null;
  };
  const cell=(text,expected)=>expected==null||expected==='—'||expected===text?`<td>${text}</td>`:`<td class="differs">${text}<small>${t('标答：{x}',{x:expected})}</small></td>`;
  page.innerHTML=`<a class="back" href="#uses">← 全部类型</a>
  <div class="useHead"><div><h1>${use.name}</h1><p>${use.need}</p><p>${t('本组 {n} 条：{titles}',{n:use.videos.length,titles:use.videos.map(n=>videos[n].title).join(list)})}</p></div>
   <div class="verdict big">${gap<2?`<b>${t('{a} 和 {b} 相差不到 2 分',{a:short[best],b:short[second]})}</b><small>按下面的单项挑</small>`:`<b>${t('{who} 本组均分最高',{who:dot(best)+short[best]})}</b><small>${t('领先第二名 {gap} 分 · 只有 {n} 条样本',{gap:f(gap),n:use.videos.length})}</small>`}
   <span>${models.map((m,n)=>short[n]+' '+f(vals[n])).join(' · ')}</span></div></div>
  <section class="block"><div class="blockHead"><h2>这类视频最关心的几项</h2><small>本组平均，满分 100。<a class="text" href="#overview/method">每项怎么算 →</a></small></div>
   <div class="scroll"><table class="ladder"><thead><tr><th>能拆出的信息</th>${legend()}</tr></thead><tbody>${use.focus.map(row).join('')}</tbody></table></div>
   <details class="more"><summary>${t('其他 {n} 项',{n:rest.length})}</summary><div class="scroll"><table class="ladder"><thead><tr><th>能拆出的信息</th>${legend()}</tr></thead><tbody>${rest.map(row).join('')}</tbody></table></div></details></section>
  <section class="block sheet"><div class="blockHead"><h2>看看拆出来是什么样</h2><small>黄色表示景别、运镜或制作方式与重叠时间最长的标答片段不同。</small></div>
   <div class="clipTabs" role="group" aria-label="${use.name}">${use.videos.map(n=>`<a href="#use/${use.key}/${n}/${j}" aria-current="${n===i}">${poster(n)}<span>${videos[n].title}</span></a>`).join('')}</div>
   <div class="sheetBar"><div class="who" role="group" aria-label="选择答卷">${['标答',...short].map((m,n)=>`<a href="#use/${use.key}/${i}/${n}" aria-current="${n===j}" style="--tone:${colors[n]}">${m}${n?` <b>${f(v.scores[n-1].total)}</b>`:''}</a>`).join('')}</div>
    <div class="links"><a class="text" href="#reel/${i}">看片段点评 →</a><a class="text" href="#video/${i}">九维明细 →</a></div></div>
   <div class="facts"><span>${t('{n} 条分镜',{n:'<b>'+sheet.shots.length+'</b>'})}${j?`<small>${t('标答 {n}',{n:truth.shots.length})}</small>`:''}</span><span>${t('{n} 个切点',{n:'<b>'+sheet.cuts+'</b>'})}${j?`<small>${t('标答 {n}',{n:truth.cuts})}</small>`:''}</span>
    <span>${t('做法：{x}',{x:'<b>'+(makes.length?makes.join(list):'没有判断')+'</b>'})}</span><span><b>${f(v.duration)} s</b></span></div>
   ${j?`<div class="finding"><b>${question}</b><p>${finding}</p></div>`:''}
   <div class="shotHint">分镜时间按原片计算。点击绿色时间，定位到站内可播放的画面。${first>=12?'<button class="findShot">跳到可看片段</button>':''}</div>
   <div class="scroll"><table class="shots"><thead><tr><th>#</th><th>时间</th><th>景别 · 运镜</th><th>怎么做的</th><th>画面内容</th></tr></thead>
   <tbody>${sheet.shots.map(([a,b,size,camera,make,points],n)=>`<tr ${long&&n>=12?'class="extra" hidden':''}><td>${n+1}</td><td>${shotTime(a,b)}</td>
    ${cell([size,...camera].filter(Boolean).join(' · ')||'—',ref(a,b,r=>[r[2],...r[3]].filter(Boolean).join(' · ')||'—'))}${cell(make.join(' + ')||'—',ref(a,b,r=>r[4].join(' + ')||'—'))}<td>${esc(points.join(sep))||'—'}</td></tr>`).join('')}</tbody></table></div>
   ${long?`<button class="showAll">${t('展开全部 {n} 条分镜',{n:sheet.shots.length})}</button>`:''}
   <div class="extras"><div><h3>故事要点</h3><ul>${sheet.story.map(s=>`<li>${esc(s)}</li>`).join('')}</ul></div>
    <div><h3>人物、道具和场景</h3><ul>${sheet.cast.slice(0,8).map(([kind,points])=>`<li><i>${kind}</i>${esc(points.join(sep))}</li>`).join('')}${sheet.cast.length>8?`<li class="muted">${t('还有 {n} 个',{n:sheet.cast.length-8})}</li>`:''}</ul></div></div>
   <p class="note">画面描述由裁判按答卷整理。台词、屏幕文字原文和原始答卷不公开。完整视频请到原平台观看。</p></section>`;
  const all=page.querySelector('.showAll');
  const jump=page.querySelector('.findShot');
  if(all)all.onclick=()=>{
   page.querySelectorAll('.shots .extra').forEach(r=>r.hidden=false);
   all.remove();jump?.remove();
  };
  if(jump)jump.onclick=()=>{
   all.click();
   const target=page.querySelector('.shotTime');
   target.focus({preventScroll:true});
   target.scrollIntoView({block:'center'});
  };
 }

 const choices=new Map();
 const anchors=['uses','abilities','picks'];
 function owns(name){return !name||name==='home'||name==='use'||anchors.includes(name)}
 function show(name,arg,a,b){
  const use=uses.find(u=>u.key===arg);
  page.hidden=false;
  if(name==='use'&&use){
   const i=use.videos.includes(Number(a))?Number(a):use.videos[0];
   const answer=Number(b);
   const j=Number.isInteger(answer)&&answer>=0&&answer<=models.length?answer:1;
   const continuing=page.dataset.group===use.key;
   const expanded=continuing&&page.querySelector('details.more').open;
   const tabs=page.querySelector('.clipTabs');
   const offset=continuing?tabs.getBoundingClientRect().top:null;
   const from=continuing?tabs.scrollLeft:0;
   const focusBar=document.activeElement.closest('.clipTabs,.who');
   choices.set(i,j);
   cinema.restore(i);
   detail(use,i,j);
   page.dataset.group=use.key;
   page.querySelector('details.more').open=expanded;
   const bar=page.querySelector('.clipTabs'),current=bar.querySelector('[aria-current=true]');
   bar.scrollLeft=from;
   if(current.offsetLeft<bar.scrollLeft||current.offsetLeft+current.offsetWidth>bar.scrollLeft+bar.clientWidth){
    bar.scrollLeft=current.offsetLeft-(bar.clientWidth-current.offsetWidth)/2;
   }
   if(continuing){
    window.scrollBy(0,bar.getBoundingClientRect().top-offset);
    if(focusBar)page.querySelector(focusBar===tabs?'.clipTabs [aria-current=true]':'.who [aria-current=true]').focus({preventScroll:true});
   }else if(a!=null)page.querySelector('.sheet').scrollIntoView();
   else window.scrollTo(0,0);
  }else{
   delete page.dataset.group;
   landing();
   if(anchors.includes(name))$('#'+name).scrollIntoView();
   else window.scrollTo(0,0);
  }
  for(const a of nav.children){
   const on=a===link;a.classList.toggle('on',on);
   if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  }
 }
 function hide(){page.hidden=true;delete page.dataset.group;page.replaceChildren()}
 const sheetLink=i=>'#use/'+uses.find(u=>u.videos.includes(i)).key+'/'+i+'/'+(choices.get(i)??1);
 return {owns,show,hide,sheetLink};
}
