# 结构化事实表

写完上面的拆解后，在答卷最后附一个 ```json 代码块，只放能用时间和枚举表达的事实。打分器直接读这个代码块，不经过判官，所以时间写你实际判断的值，不确定的条目宁可不写。字段名和取值必须照下面写。

```json
{
  "duration": 6.0,
  "cuts": [{"t": 2.4, "type": "hard"}, {"t": [4.1, 4.6], "type": "dissolve"}],
  "speed": [{"t": [3.0, 6.0], "type": "fast"}],
  "texts": [{"t": [0.5, 2.5], "type": "title", "cell": 2, "text": "今日推荐", "added": true}],
  "sfx": [1.2, 2.52],
  "music": {"present": true, "bpm": 120},
  "sync_events": [{"audio_t": 2.52, "visual_t": 2.4, "audio_event": "sfx", "visual_event": "cut"}],
  "segments": [{"t": [0, 2.4], "generation": "code_render"}, {"t": [2.4, 6.0], "generation": "screen_capture"}]
}
```

- `duration`：视频总时长，秒。
- `cuts`：镜头之间的切换。硬切 `hard` 只写一个时间点；`dissolve`、`fade`、`wipe`、`whip`、`occlusion`、`morph`、`other` 写起止区间。镜头内的闪光、灯光变化、急推急拉不算切。片头片尾的淡入淡出不算。
- `speed`：变速区间，`slow`、`fast`、`timelapse`、`reverse`。
- `texts`：画面上的文字和贴纸。`type` 取 `subtitle`、`title`、`label`、`sticker`、`pip`、`template`；`cell` 是九宫格位置，1 左上、2 上中、3 右上，依此类推到 9 右下；`added` 表示是否后期叠加。
- `sfx`：音效的起点，秒。
- `music`：有没有配乐；能判断节拍时写 `bpm`。
- `sync_events`：有明确对应关系的声音和画面事件。`audio_event` 取 `beat`、`drop`、`speech`、`sfx`、`music_change`；`visual_event` 取 `cut`、`action`、`light`、`text`、`camera`、`lips`、`other`。没有证据就留空数组。
- `segments`：从 0 到结尾首尾相接，逐段写画面的生成方式：`live_action`、`ai_video`、`ai_image`、`drawn`、`code_render`、`cg_3d`、`stop_motion`、`screen_capture`、`mixed`。判断不了写 `unknown`。

没有的项写空数组。代码块必须是合法 JSON。
