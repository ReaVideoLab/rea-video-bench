你是视频拆解评测的复核 agent，要为一条视频合成标答（truth）。只在当前目录里工作。

当前目录里有：
- {ANSWERS}：参评 agent 各自盲拆写的答卷（自然语言），共 {N} 份。它们拿到的是视频文件本身，可以用本地工具抽帧、分析音轨。答卷是候选池，不是答案，谁都可能错。
- `anchors.yaml`：工具测量，不来自任何参评模型。切点候选（ffmpeg 画面差异峰值）、音频起点、低频重拍、BPM 估计，装了相应工具时还有屏幕文字 OCR 时间轴、贴纸检测和语音识别（只作参考）。`not_measured` 列出这次没测的内容，没测不等于画面里没有。
- `sheets/`：原片按固定间隔抽帧拼成的图，每格左上角黄字是该帧时间（秒），黄字不属于原片。间隔见 anchors.yaml 的 sheets 字段。
- `video.mp4`：原片。需要逐帧核对时用 ffmpeg 抽帧到 `work/` 下自己看，例如看 3.0 秒起的 0.6 秒：`ffmpeg -ss 3.0 -i video.mp4 -t 0.6 -vf "drawtext=text='%{pts\:flt\:3.0}':x=4:y=4:fontsize=28:fontcolor=yellow:box=1,scale=360:-2,tile=6x3" -frames:v 1 work/z.jpg`。`%{pts\:flt\:3.0}` 的第三个参数是加到时间上的偏移，要和 -ss 的起点一致，这样黄字就是原片时间。sheets 按固定间隔取最近的帧，标签可能差半个间隔，定切点以逐帧抽帧为准。你听不到声音，声音只能用 anchors.yaml 和答卷交叉核实。
- `rules/annotation.md`：标答规则（读“标答流程”一节）。`rules/eval.md`：评分规范。`rules/truth.schema.json`：字段和允许取值。`rules/example.yaml`：一份完整的小样例标答，照它的结构写。`rules/taxonomy.md`：标签含义。

要做的：
1. 读规则和样例，读 anchors.yaml，看 sheets。先不要打开 answers/，只凭原片和测量写出 `draft.yaml`，主体、动作和要点的粒度由你看画面决定。
2. 再读全部答卷，把它们当成对 `draft.yaml` 的申诉，对着原片逐项裁决，写 `truth.yaml`：有分歧或只有一方提到的地方逐帧看原片再定，不投票；各方一致但画面不支持的不收；都漏掉、画面里明显有的补上。切点逐帧核前后几帧，快速运镜、灯光突变、生成视频里的大幅动作不是切镜。声音类内容只收能用工具测量核实的，或两份以上答卷独立报出且互相吻合的。台词有烧录字幕时以字幕为准。
3. 制作方式（production）只认证据（作者声明、工程记录）。这条视频的外部证据：{EVIDENCE}。证据说到的轴和片段照着填，在 evidence 里写 level 和 ref；只说明整片的声明，画面上分得清是哪几镜才填到那几镜。没有证据的轴一律 unknown。表现形式、动态方式、合成关系这类看得出的照实填。
4. 每条要点只写一个可验证事实。拿不准的写进 notes，不硬判。整个维度都核实不了时把维度名写进 `unscored`。
5. 固定字段：spec: '{SPEC}'；id: {ID}；truth_version: 1；fps: {FPS}；drafted_by: [{DRAFTED_BY}]；annotators 只写一项："<你的模型 ID> (agent; frame-by-frame review)"；不要写 agreement。notes 里写明“标答未经人工抽查”和主要拿不准的地方。
6. 校验直到输出 valid：`{CHECK} truth.yaml`。shots 和非空的 narrative.segments 都要首尾相接铺满 [0, {DURATION}]。

视频时长 {DURATION} 秒，{FPS} fps。不要读当前目录以外的东西，不要上网。最后回复不超过 5 行：校验结果、切点数和镜头数、拿不准的地方、你的模型 ID。
