// Leaderboards on the landing page: overall first, then by ability.
// Two models share a rank when the 95% interval of their paired difference includes zero.
function createBoard({abilities,count,t}){
 const en=document.documentElement.lang==='en';
 const join=list=>list.map(j=>short[j]).join(en?' and ':' \u548c ');

 // Resample videos in pairs, as scripts/aggregate.py does for the total. Seeded, so every visit agrees.
 function interval(k,a,b){
  const diffs=videos.map(v=>v.scores[a][k]==null||v.scores[b][k]==null?null:v.scores[a][k]-v.scores[b][k]).filter(d=>d!=null);
  let seed=20261216;
  const random=()=>{seed=(seed+0x6d2b79f5)|0;let x=Math.imul(seed^seed>>>15,1|seed);x=x+Math.imul(x^x>>>7,61|x)^x;return((x^x>>>14)>>>0)/4294967296};
  const means=Array.from({length:2000},()=>sum(diffs.map(()=>diffs[Math.floor(random()*diffs.length)]))/diffs.length).sort((x,y)=>x-y);
  return [means[50],means[1949]];
 }
 const totalInterval=(a,b)=>{
  const same=summary.pairs[models[a]+'-'+models[b]];
  if(same)return same.slice(1);
  const [,lo,hi]=summary.pairs[models[b]+'-'+models[a]];
  return [-hi,-lo];
 };
 const score=(j,k)=>summary.overall[models[j]][k];
 // A rank counts the models that are clearly ahead.
 function ranking(k){
  const clear=k==='total'?totalInterval:(a,b)=>interval(k,a,b);
  const ids=models.map((_,j)=>j);
  return ids.map(j=>({j,score:score(j,k),rank:1+ids.filter(o=>o!==j&&score(o,k)>score(j,k)&&clear(o,j)[0]>0).length}))
   .sort((a,b)=>b.score-a.score);
 }
 const tied=list=>list.filter(r=>r.rank===1).map(r=>r.j);

 function overall(){
  const list=ranking('total'), top=tied(list);
  return `<section class="podium" id="overall" aria-labelledby="overallTitle">
   <div class="podiumHead"><span class="level">总榜</span><h2 id="overallTitle">综合得分</h2><small>${t('{n} 条视频 · 九项加权 · 满分 100',{n:videos.length})}</small></div>
   <ol>${list.map(({j,score,rank})=>`<li class="${rank===1?'first':''}" style="--c:${colors[j+1]};--v:${score}%">
    <span class="rank" aria-label="${t('第 {n} 名',{n:rank})}">${rank}</span><span class="name">${names[j+1]}</span>
    <b class="score" data-count="${score}">${f(score)}</b><span class="meter"><i></i></span></li>`).join('')}</ol>
   <p>${top.length>1?`<b>${t('{who} 并列第一。',{who:join(top)})}</b>`:`<b>${t('{who} 排第一。',{who:join(top)})}</b>`}分差的 95% 区间包含 0 时算并列。<a class="text" href="#overview/method">看分差区间 →</a></p></section>`;
 }

 const low=40, at=n=>(Math.max(low,n)-low)/(100-low)*100;
 function byAbility(){
  const rows=abilities.map(([k,name,hint])=>({k,name,hint,list:ranking(k),mean:sum(models.map((_,j)=>score(j,k)))/models.length}))
   .sort((a,b)=>b.mean-a.mean);
  return `<section class="block" id="abilities"><div class="blockHead"><div><span class="level">分榜</span><h2>按能力看</h2></div><small>按三家均分从高到低排。亮起的分数明显领先，没有亮起的行，三家分不出高下。</small></div>
   <div class="board">
    <div class="boardRow boardHead" aria-hidden="true"><span>能力</span><span class="axis">${[40,60,80,100].map(n=>`<i style="left:${at(n)}%">${n}</i>`).join('')}</span>${short.map((m,j)=>`<span class="num">${dot(j)}${m}</span>`).join('')}<span>结论</span></div>
    ${rows.map(({k,name,hint,list})=>{
     const top=tied(list), even=top.length===models.length, value=j=>score(j,k);
     const lead=j=>!even&&top.includes(j)?'lead':'';
     const verdict=even?'三家接近':t(top.length>1?'{who} 并列':'{who} 领先',{who:join(top)});
     return `<a class="boardRow ${even?'even':''}" aria-label="${name}${en?': ':'\uff1a'}${models.map((_,j)=>short[j]+' '+f(value(j))).join(en?', ':'\u3001')} · ${verdict}" href="#video/${examples[k]}/${k}"><span class="what"><b>${name}</b>${count(k)}<small>${hint}</small></span>
      <span class="lanes">${models.map((_,j)=>`<i class="${lead(j)}" style="--c:${colors[j+1]};--x:${at(value(j))}%"></i>`).join('')}</span>
      ${models.map((_,j)=>`<span class="num ${lead(j)}" data-model="${short[j]}" style="--c:${colors[j+1]}">${f(value(j))}</span>`).join('')}
      <span class="call">${verdict}</span></a>`}).join('')}</div>
   <p class="note"><b>音乐卡点三家都不到 60 分</b>，剪辑时要回听原声。点任意一行看案例。<a class="text" href="#overview/method">每项怎么算 →</a></p></section>`;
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
 return {overall,byAbility,strip,enliven,ranking};
}
