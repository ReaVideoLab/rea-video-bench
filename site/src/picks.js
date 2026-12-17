// Which model to try first for a job, with the evidence behind it. Embedded in board.js.
// "Steady" means ahead of both others with a 95% interval that excludes zero.
function createPicks({t,esc}){
 const jobs=[
  ['拆解复杂动作和先后步骤','motion'],
  ['认清跨镜头的人物和道具','identity'],
  ['分析摄影、景别和运镜','visual'],
  ['尽量减少错误切镜','false_cuts_per_min'],
  ['尽量避免漏掉切点','cuts_missed'],
  ['拆解故事和剧情','narrative'],
  ['快速完成批量任务','seconds'],
  ['精确进行音乐卡点','sync']
 ];
 const units={false_cuts_per_min:'平均每分钟多切 {x} 次',cuts_missed:'平均每条漏切 {x} 个',seconds:'平均每条 {x} 秒'};
 const value=(j,k)=>k==='seconds'?summary.run[models[j]].mean_seconds:k in units?summary.diagnostics[models[j]][k]:summary.overall[models[j]][k];
 // How far a is ahead of b, as [difference, low, high, videos]. For counts and time, less is better.
 function ahead(k,a,b){
  const pairs=k==='total'?summary.pairs:summary.gaps[k], straight=pairs[models[a]+'-'+models[b]];
  const [d,lo,hi,n]=straight??(([d,lo,hi,n])=>[-d,-hi,-lo,n])(pairs[models[b]+'-'+models[a]]);
  return k in units?[-d,-hi,-lo,n]:[d,lo,hi,n];
 }
 const order=k=>models.map((_,j)=>j).sort((a,b)=>(k in units?1:-1)*(value(a,k)-value(b,k)));
 function judge(k){
  const [first,second,last]=order(k);
  if(k==='sync')return {call:'需要人工复核',level:'样本不足',cls:'none'};
  if(!(k in units)&&value(first,k)-value(last,k)<2)return {call:'三家均可',level:'差距较小',cls:'none'};
  const steady=[second,last].every(j=>ahead(k,first,j)[1]>0);
  return {first,call:dot(first)+short[first],level:steady?'较强':k==='seconds'?'本轮用时最短':'初步',cls:steady?'good':'check'};
 }
 const num=(n,k)=>k==='seconds'?String(Math.round(n)):f(n);
 function detail(k){
  const [first,second]=order(k),[d,lo,hi]=ahead(k,first,second);
  const all=order(k).map(j=>short[j]+' '+num(value(j,k),k)).join(' · ');
  if(k==='sync')return all+'<br>'+t('三家均分都不到 60，卡点类视频只有 {n} 条',{n:4});
  const said=k in units?t(units[k],{x:all}):all;
  return said+'<br>'+t('与第二名相差 {d}，95% 区间 {lo} 至 {hi}',{d:num(d,k),lo:num(lo,k),hi:num(hi,k)});
 }
 function table(){
  return `<section class="block" id="picks"><div class="blockHead"><div><span class="level">选型</span><h2>按要做的事选模型</h2></div><small>${t('{n} 条视频，每家每条一次。标答由 AI 写成，没有人工复核。',{n:videos.length})}</small></div>
   <div class="picks" role="table" aria-label="按要做的事选模型"><div class="job jobHead" role="row"><span role="columnheader">我想做什么</span><span role="columnheader">优先尝试</span><span role="columnheader">当前证据</span></div>
   ${jobs.map(([job,k])=>{const {call,level,cls}=judge(k);return `<div class="job" role="row"><b role="cell">${esc(job)}</b><span class="try" role="cell">${call}</span><span class="why" role="cell"><em class="tier ${cls}">${level}</em><small>${detail(k)}</small></span></div>`}).join('')}</div>
   <p class="note"><b>较强</b>：对另外两家的分差区间都不含 0。<b>初步</b>：均值最好，但至少有一家的区间含 0，换一批视频可能变。</p></section>`;
 }
 return {table,ahead,order,judge};
}
