import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';

const catalog = name => readFile(new URL('./locales/en/' + name + '.json', import.meta.url), 'utf8').then(JSON.parse);
const [messages, terms, clips, actions] = await Promise.all(['interface','terms','videos','actions'].map(catalog));

function lookup(dict, key) {
  assert.ok(Object.hasOwn(dict, key), 'Missing English translation for ' + key);
  return dict[key];
}

function englishData(original) {
  const data = structuredClone(original);
  const term = word => lookup(terms, word);
  for (const k of Object.keys(data.dims)) data.dims[k] = term(data.dims[k]);
  for (const k of ['by_group', 'group_n']) {
    data.summary[k] = Object.fromEntries(Object.entries(data.summary[k]).map(([group,value]) => [term(group),value]));
  }
  for (const v of data.videos) {
    v.group = term(v.group);
    const [title, content, attribution, page] = lookup(clips, v.id);
    Object.assign(v, {title, content, attribution, page: page ?? v.page.replace('视频', 'video')});
    for (const doc of v.docs) {
      for (const [k, events] of Object.entries(doc.lanes)) {
        for (const event of events) {
          const label = event[2];
          event[2] = k === 'motion' ? lookup(actions, label) :
            label.replace(/\p{Script=Han}+/gu, term).replaceAll('、', ', ').replace(/^1 subjects$/, '1 subject');
        }
      }
    }
  }
  return data;
}

// Translate the shared template at build time, before inserting any benchmark data.
// Match whole sentences before shorter phrases that also appear in those sentences.
const escape = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const phrases = new RegExp(Object.keys(messages).sort((a,b)=>b.length-a.length).map(escape).join('|'), 'gu');
export function english(template, data) {
  const page = template.replace(phrases, text => messages[text])
    .replace('lang="zh-CN"', 'lang="en"').replace("'replays/'","'replays-en/'");
  const translated = englishData(data);
  const missing = (page + JSON.stringify(translated)).match(/.{0,20}[\p{Script=Han}，。：；（）、].{0,20}/gu);
  assert.ok(!missing, 'Untranslated content: ' + missing?.slice(0,5));
  return [page, translated];
}
