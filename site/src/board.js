// Leaderboards on the landing page: overall first, then by ability.
// Two models share a rank when the 95% interval of their paired difference includes zero.
// The intervals come from scripts/aggregate.py.
function createBoard({abilities,count,t,esc}){
 const en=document.documentElement.lang==='en';
 const join=list=>list.map(j=>short[j]).join(en?' and ':' \u548c ');

 const picks=/*PICKS*/null({t,esc});
 const score=(j,k)=>summary.overall[models[j]][k];
 // A rank counts the models that are clearly ahead.
 function ranking(k){
  const ids=models.map((_,j)=>j);
  return ids.map(j=>({j,score:score(j,k),rank:1+ids.filter(o=>o!==j&&score(o,k)>score(j,k)&&picks.ahead(k,o,j)[1]>0).length}))
   .sort((a,b)=>b.score-a.score);
 }
 const tied=list=>list.filter(r=>r.rank===1).map(r=>r.j);

 // Sample size, gap and review status, so the top mean is not read as a settled win.
 function trust([first,second]){
  const [d,lo,hi]=picks.ahead('total',first.j,second.j);
  const flips=Object.entries(summary.rank_changes.without_dimension);
  const names=Object.fromEntries(abilities.map(([k,name])=>[k,name]));
  return `<dl class="trust"><div><dt>样本</dt><dd>${t('{n} 条视频，各跑 1 次',{n:videos.length})}</dd></div>
   <div><dt>${t('{a} 领先 {b}',{a:short[first.j],b:short[second.j]})}</dt><dd>${t('{d} 分，区间 {lo} 至 {hi}',{d:f(d),lo:f(lo),hi:f(hi)})}</dd></div>
   <div><dt>标答</dt><dd>AI 写成，没有人工复核</dd></div></dl>
   <p>${flips.map(([k,order])=>t('不算「{x}」这一项，{who} 会排到第一。',{x:names[k],who:short[models.indexOf(order[0])]})).join('')}${t('不看视频、每 3 秒切一刀的答卷得 {x} 分。',{x:f(summary.baselines.every_3s.total)})}<a class="text" href="#overview/method">看分差区间 →</a></p>`;
 }

 function overall(){
  const list=ranking('total'), top=tied(list);
  return `<section class="podium" id="overall" aria-labelledby="overallTitle">
   <div class="podiumHead"><span class="level">总榜</span><h2 id="overallTitle">综合得分</h2><small>${t('{n} 条视频 · 九项加权 · 满分 100',{n:videos.length})}</small></div>
   <ol>${list.map(({j,score,rank})=>`<li class="${rank===1?'first':''}" style="--c:${colors[j+1]};--v:${score}%">
    <span class="rank" aria-label="${t('第 {n} 名',{n:rank})}">${rank}</span><span class="name">${names[j+1]}</span>
    <b class="score" data-count="${score}">${f(score)}</b><span class="meter"><i></i></span></li>`).join('')}</ol>
   <p>${top.length>1?`<b>${t('{who} 并列第一。',{who:join(top)})}</b>`:`<b>${t('{who} 排第一。',{who:join(top)})}</b>`}分差的 95% 区间包含 0 时算并列。</p>${trust(list)}</section>`;
 }

 const low=40, at=n=>(Math.max(low,n)-low)/(100-low)*100;
 function byAbility(){
  const rows=abilities.map(([k,name,hint])=>({k,name,hint,list:ranking(k),mean:sum(models.map((_,j)=>score(j,k)))/models.length}))
   .sort((a,b)=>b.mean-a.mean);
  return `<section class="block" id="abilities"><div class="blockHead"><div><span class="level">分榜</span><h2>按能力看</h2></div><small>按三家均分从高到低排。亮起的分数领先较稳定，没有亮起的行，只能说谁的均分最高。</small></div>
   <div class="board">
    <div class="boardRow boardHead" aria-hidden="true"><span>能力</span><span class="axis">${[40,60,80,100].map(n=>`<i style="left:${at(n)}%">${n}</i>`).join('')}</span>${short.map((m,j)=>`<span class="num">${dot(j)}${m}</span>`).join('')}<span>结论</span></div>
    ${rows.map(({k,name,hint,list})=>{
     const top=tied(list), even=top.length===models.length, value=j=>score(j,k);
     const lead=j=>!even&&top.includes(j)?'lead':'';
     const spread=list[0].score-list[2].score;
     const verdict=even?(spread<2?'三家接近':t('{who} 均分最高，领先不稳定',{who:short[list[0].j]})):t(top.length>1?'{who} 并列':'{who} 领先较稳定',{who:join(top)});
     return `<a class="boardRow ${even?'even':''}" aria-label="${name}${en?': ':'\uff1a'}${models.map((_,j)=>short[j]+' '+f(value(j))).join(en?', ':'\u3001')} · ${verdict}" href="#video/${examples[k]}/${k}"><span class="what"><b>${name}</b>${count(k)}<small>${hint}</small></span>
      <span class="lanes">${models.map((_,j)=>`<i class="${lead(j)}" style="--c:${colors[j+1]};--x:${at(value(j))}%"></i>`).join('')}</span>
      ${models.map((_,j)=>`<span class="num ${lead(j)}" data-model="${short[j]}" style="--c:${colors[j+1]}">${f(value(j))}</span>`).join('')}
      <span class="call">${verdict}</span></a>`}).join('')}</div>
   <p class="note"><b>音乐卡点三家都不到 60 分</b>，剪辑时要回听原声。点任意一行看案例。<a class="text" href="#overview/method">每项怎么算 →</a></p>
   ${making()}</section>`;
 }

 // Recognizing how a clip was made is reported apart from the score, on clips whose makers said so.
 function making(){
  const made={ai_single_shot_mv:'AI 生成',avatar_heygen:'数字人片段由 AI 生成',live_ai_dub_vlog:'实拍，口型经过 AI 加工',anim2d_hair_love:'二维动画',stop_motion_guacamole:'实物定格拍摄',film_fan_edit_joker:'影视素材混剪'};
  const cell=m=>{const r=Object.values(m)[0];
   if(r.right>=50)return ['good',r.right>=99.5?'认出':t('认出 {p}%',{p:Math.round(r.right)})];
   return r.open>=50?['none','没下判断']:['draft','没认对'];
  };
  const rows=Object.keys(made).map(id=>videos.find(v=>v.id===id));
  const right=models.map((_,j)=>rows.filter(v=>Object.values(v.making[j])[0].right>=50).length);
  return `<details class="more making"><summary>${t('认得出是 AI 还是实拍吗？{n} 条有作者说明的视频，不计入总分',{n:rows.length})}</summary>
   <div class="scroll"><table class="ladder"><thead><tr><th>作者或发布方的说明</th>${legend()}</tr></thead><tbody>
   ${rows.map(v=>`<tr><td><b>${made[v.id]}</b><small>${v.title}</small></td>${v.making.map((m,j)=>{const [cls,text]=cell(m);return `<td data-model="${short[j]}"><span class="tier ${cls}">${text}</span></td>`}).join('')}</tr>`).join('')}
   <tr><td><b>认出的条数</b></td>${right.map((n,j)=>`<td data-model="${short[j]}"><b>${n} / ${rows.length}</b></td>`).join('')}</tr></tbody></table></div>
   <p class="note">「画面形式」高分只说明看得出写实、动画或图文，不代表能识别 AI 视频。提示词要求依据不足时写未知，所以没下判断不等于认错。</p></details>`;
 }

 function strip(){
  const tile=copy=>(_,i)=>`<a href="#reel/${i}" ${copy?'tabindex="-1"':''}>${cinema.thumbnail(videos[i])}<span>${videos[i].title}</span></a>`;
  return `<div class="strip"><div class="track"><div>${videos.map(tile(false)).join('')}</div><div aria-hidden="true">${videos.map(tile(true)).join('')}</div></div>
   <button type="button" class="hold" aria-pressed="false">暂停滚动</button></div>`;
 }

 // Motion only decorates: without it, or before it runs, every number and bar is already final.
 function enliven(root){
  const strip=root.querySelector('.strip'), hold=strip.querySelector('.hold');
  hold.onclick=()=>hold.setAttribute('aria-pressed',String(strip.classList.toggle('held')));
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const watch=new IntersectionObserver(entries=>entries.forEach(e=>{
   if(!e.isIntersecting)return;
   watch.unobserve(e.target);e.target.classList.add('enter');
   e.target.querySelectorAll('[data-count]').forEach(el=>{
    const end=Number(el.dataset.count), start=performance.now();
    const step=now=>{const p=Math.min(1,(now-start)/900);el.textContent=f(end*(1-(1-p)**3));if(p<1&&el.isConnected)requestAnimationFrame(step)};
    requestAnimationFrame(step);
   });
  }),{threshold:.15});
  root.querySelectorAll('.podium,.board').forEach(el=>watch.observe(el));
 }
 return {overall,byAbility,strip,enliven,ranking,picks:picks.table};
}
