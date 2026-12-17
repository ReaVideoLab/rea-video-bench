// Vercel builds from a clean checkout. Never read local-replays or the raw run.
import { readFile, writeFile, mkdir, copyFile, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { Script } from 'node:vm';
import { createHash } from 'node:crypto';
import { english } from './localize.mjs';
import assert from 'node:assert/strict';

process.chdir(fileURLToPath(new URL('..', import.meta.url)));
const read = path => readFile(path, 'utf8');
const cinema = await read('site/src/cinema.js');
const picks = await read('site/src/picks.js');
const board = (await read('site/src/board.js')).replace('/*PICKS*/null', () => '(' + picks + ')');
const homeScript = (await read('site/src/home.js')).replace('/*BOARD*/null', () => '(' + board + ')');
const template = (await read('site/src/studio.html')).replace('/*CINEMA*/null', () =>
  '(' + cinema + ')(/*SCENES*/{})').replace('/*HOME*/null', () => '(' + homeScript + ')(/*SHEETS*/{})');
const marker = '/*DATA*/{}';
assert.equal(template.split(marker).length, 2, 'Missing or duplicated template marker');
const data = JSON.parse(await readFile('site/data/results.json', 'utf8'));
const { videos, dims, summary, models } = data;
assert.equal(data.publicView, true);
assert.deepEqual(models, ['gpt', 'gemini', 'opus']);
assert.equal(Object.keys(dims).length, 9);
assert.equal(new Set(videos.map(v => v.id)).size, videos.length);
assert.deepEqual(videos.map(v => v.id), summary.videos);
for (const [group, n] of Object.entries(summary.group_n)) {
  assert.equal(videos.filter(v => v.group === group).length, n, group);
}
for (const v of videos) {
  assert.match(v.id, /^[a-z0-9_]+$/);
  assert.ok(Object.hasOwn(summary.group_n, v.group));
  assert.equal(v.scores.length, models.length);
  assert.equal(v.docs.length, models.length + 1);
  for (const k of Object.keys(dims)) {
    assert.ok(v.docs.every(d => Array.isArray(d.lanes[k])));
    for (const s of v.scores) {
      assert.ok(s[k] === null || (Number.isFinite(s[k]) && s[k] >= 0 && s[k] <= 100));
    }
  }
}
// Only the approved commentary windows and two frames per clip can ship.
// Pin every byte, so a source file accidentally substituted for a cut fails closed.
const scenes = JSON.parse(await read('site/data/scenes.json'));
const excerpts = JSON.parse(await read('site/data/excerpts.json'));
assert.deepEqual(Object.keys(scenes).sort(), videos.map(v=>v.id).sort());
const assets = ['favicon.ico', 'favicon.svg'];
for (const [id, scene] of Object.entries(scenes)) {
  const v = videos.find(item=>item.id===id);
  const record = excerpts[id];
  const {window:[start,end],at,frames,dim} = scene;
  assert.ok(start>=0 && start<=at && at<end && end<=v.duration && end-start<=5, id);
  assert.ok(start<=frames[0] && frames[0]<frames[1] && frames[1]<end, id);
  assert.ok(v.scores.every(s=>Number.isFinite(s[dim])),id);
  assert.deepEqual(record.window,scene.window);
  assert.deepEqual(record.frames,frames);
  assert.equal(record.peaks.length,180);
  for(const lang of ['en','zh']){
    assert.equal(scene.cues[lang].length,2,id);
    assert.ok(scene.cues[lang].every(s=>typeof s==='string' && s && !s.includes('<')),id);
    assert.equal(scene[lang].length,7);
    assert.ok(scene[lang].every(s=>typeof s==='string' && s && !s.includes('<')));
  }
  assert.doesNotMatch([...scene.en,...scene.cues.en].join(''),/\p{Script=Han}/u);
  for(const suffix of ['mp4','a.webp','b.webp']){
    const asset='excerpts/'+id+'.'+suffix;
    const bytes=await readFile('site/'+asset);
    assert.equal(createHash('sha256').update(bytes).digest('hex'),record.hashes[suffix],asset);
    assets.push(asset);
  }
}
// Shot-by-shot breakdowns: codes become labels here, free text is looked up in the English catalog.
const sheets = JSON.parse(await read('site/data/breakdowns.json'));
const sheetText = JSON.parse(await read('site/locales/en/breakdowns.json'));
assert.deepEqual(Object.keys(sheets).sort(), videos.map(v=>v.id).sort());
const LABELS = {
  ELS:['大远景','Extreme wide'], LS:['远景','Wide'], FS:['全身','Full shot'], MS:['中景','Medium'],
  MCU:['中近景','Medium close-up'], CU:['近景','Close'], ECU:['特写','Close-up'],
  static:['固定','Static'], push:['推镜','Push in'], pull:['拉镜','Pull out'], zoom:['变焦','Zoom'],
  handheld:['手持','Handheld'], follow:['跟拍','Tracking'], pan:['横摇','Pan'], pedestal:['升降','Pedestal'],
  orbit:['环绕','Orbit'], truck:['横移','Truck'], tilt:['纵摇','Tilt'],
  live_action:['实拍','Live action'], ai_video:['AI 视频','AI video'], ai_image:['AI 图片','AI image'],
  cg_3d:['三维渲染','3D render'], code_render:['代码渲染','Code render'], stop_motion:['定格拍摄','Stop motion'],
  drawn:['手绘动画','Drawn animation'], mixed:['实拍和 AI 混合','Live + AI'],
  motion_transfer:['动作迁移','Motion transfer'], lipsync:['对口型','Lip sync'], inpaint:['局部替换','Inpainting'],
  person:['人物','Person'], product:['商品','Product'], prop:['道具','Prop'], scene:['场景','Scene'], animal:['动物','Animal'],
  text:['文字','Text'], other:['其他','Other'],
};
function localSheets(lang) {
  const n = lang === 'zh' ? 0 : 1;
  const label = code => { assert.ok(Object.hasOwn(LABELS, code), 'Missing label for ' + code); return LABELS[code][n]; };
  const text = s => n === 0 || !/\p{Script=Han}/u.test(s) ? s : (assert.ok(Object.hasOwn(sheetText, s), 'Missing English for ' + s), sheetText[s]);
  return Object.fromEntries(Object.entries(sheets).map(([id, docs]) => [id, docs.map(d => ({
    shots: d.shots.map(([a, b, size, camera, make, points]) => [a, b, size && label(size), camera.map(label), make.map(label), points.map(text)]),
    story: d.story.map(text), cast: d.cast.map(([kind, points]) => [label(kind), points.map(text)]), cuts: d.cuts,
  }))]));
}
const cinemaStyle = (await read('site/src/cinema.css')) + (await read('site/src/home.css')) + (await read('site/src/board.css'));
const controls = await read('site/src/language.html');
const [picker, styles, script] = controls.split(/<\/?(?:style|script)>/).filter(s => s.trim());
const pages = [
  ['index.html', 'replays-en', ...english(template, data)],
  ['zh.html', 'replays', template, data],
];
await mkdir('dist', {recursive:true});
const allowed = new Set(pages.flatMap(([file, dir]) => [file, dir, ...videos.map(v => dir + '/' + v.id + '.gif')]));
allowed.add('excerpts');
assets.forEach(path=>allowed.add(path));
for (const name of await readdir('dist', { recursive: true })) {
  assert.ok(allowed.has(name), 'Unexpected file in dist/ — use an empty build directory: ' + name);
}
await mkdir('dist/excerpts', {recursive:true});
for (const asset of assets) await copyFile('site/'+asset, 'dist/'+asset);
for (const [file, dir, source, results] of pages) {
  const lang = file==='zh.html'?'zh':'en';
  const localized = Object.fromEntries(Object.entries(scenes).map(([id,{en,zh,cues,...scene}])=>
    [id,{...scene,copy:lang==='zh'?zh:en,cues:cues[lang],peaks:excerpts[id].peaks}]));
  const payload = JSON.stringify(results);
  assert.doesNotMatch(payload, /"(answers|poster|frames|before_after|wave|file|review|action)"\s*:|data:|\.mp4|\/Users\/|\/Volumes\//i);
  const html = source.replace('</title>', `</title>
<link rel="icon" href="favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="favicon.svg" type="image/svg+xml" sizes="any">`)
    .replace('</style>', () => styles + cinemaStyle + '</style>')
    .replace('/*SCENES*/{}', () => JSON.stringify(localized))
    .replace('/*SHEETS*/{}', () => JSON.stringify(localSheets(lang)).replaceAll('<', '\\u003c'))
    .replace('</nav>', '</nav>' + picker.replace('value="' + file + '"', 'selected value="' + file + '"'))
    .replace("window.addEventListener('hashchange'", script + "window.addEventListener('hashchange'")
    .replace(marker, () => payload.replaceAll('<', '\\u003c'));
  new Script(html.split('<script>')[1].split('</script>')[0], {filename:file});
  await mkdir('dist/' + dir, {recursive:true});
  for (const v of videos) {
    const asset = dir + '/' + v.id + '.gif';
    await copyFile('docs/assets/' + asset, 'dist/' + asset);
  }
  await writeFile('dist/' + file, html);
  console.log('Built', file, 'with', videos.length, 'videos and', models.length, 'models.');
}
