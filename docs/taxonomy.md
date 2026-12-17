# 标签定义

[Schema](../schema/truth.schema.json) 列出全部枚举，[四秒合成样例](../tests/fixtures/pilot.yaml) 可直接试算。清单 method 用于选题，label、segments、ai_processed 和 real_material 兼容旧工具，不能直接抄到逐镜标答。

## 逐段制作方式

在 shots[].production 描述主层。技术结论和视觉表现独立填写。source、generation、processing、real_material 逐项在 evidence 下写 level 和 ref，无对应证据填 unknown。禁止把没看出加工写成确定没有加工。

| 字段 | 含义与取值 |
|---|---|
| source | own 自制，third_party 第三方，film 影视引用，screen 屏幕内容。影视优先于一般第三方 |
| generation | live_action 实拍，ai_video 模型生成视频，ai_image 模型生成底图，drawn 绘制，code_render 程序直接绘制，cg_3d 三维场景渲染，stop_motion 定格拍摄，screen_capture 录屏，mixed 无法单列主层的已知混合流程 |
| representation | realistic 写实，anim_2d 平面动画，anim_3d 立体动画，avatar 数字人呈现，graphic 图文版式，other 其他。按主视觉选择 |
| motion | continuous 连续，static_hold 静帧，still_motion 静图移动，frame_by_frame 逐帧变化 |
| processing | face_swap 换脸、lipsync 对口型、stylize 风格化、inpaint 局部替换、upscale 超分、motion_transfer 动作迁移。可多选，已证实无加工写 [] |
| composition | pip 画中画、split 分屏、key 抠像、overlay 叠加、mask 蒙版。只标可见合成关系，无可见叠层写 [] |
| real_material | 原片含实拍、真实照片、录屏或截图写 present，确认不含写 absent。与复刻必须提供的素材分开 |

例如代码绘制二维火柴人可同时标 code_render 和 anim_2d。程序直接绘制三维画面可标 code_render 和 anim_3d；已知基于三维场景渲染而程序只做调度时标 cg_3d。AI 底图推拉标 ai_image 和 still_motion。电影实拍引用标 film 和 live_action。无法确认软件时不能从画风猜出技术标签。

## 时间、主体与动作

- shots 按时间排列，从 1 编号。制作方式变化或中途静帧可另分段，不自动增加 cuts。硬切用单点，叠化、遮挡等转场可用区间。speed 标慢放、快放、延时、倒放。
- narrative.segments 标段落作用 hook、context、turn、info、payoff、cta、other。非叙事片可空。points 写主题和因果，每条一个事实。
- cast 标 person、animal、product、prop、scene。同一实体跨镜沿用 id。场景只作背景记录，空间事实写入镜头 points。relations 记录有向关系，主客体引用非场景 id。部件或切开后的几段可以单列，用 part_of 指向所属主体，打分时并回整体。拟人的动物记 animal。
- events 记录动作区间、主体、动作名和可选目标、方向、起始与结束状态。环境变化用 @scene，相机事件用 @camera。after 引用更早开始的事件，允许动作交叠。
- shot_size 从 ELS 大远景到 ECU 大特写。camera 可多选，区分推轨 push 和光学变焦 zoom。style.composition 记录主体布局，区别于 production.composition 的图层关系。光线按软硬、冷暖顺序写。用 points 补充空间、材质、景深等可核实事实。

## 包装与声音

- texts 包括 subtitle 逐句字幕、title 标题花字、label 标注水印、sticker 贴纸、pip 画中画、template 版式框。九宫格从左上到右下按行编号，取条目中点时的中心位置。added 指后期叠加，style 记录可辨识样式，animation 标静止、弹出、淡入淡出、跟随、滚动等。
- lines 按起点排序。voices 按说话人记录 human 真人、tts 合成、voice_clone 克隆、model_native 模型原生、singing 唱歌、unknown 未知。来源不能确认时写 unknown。music 记录有无、可选来源和 BPM。sfx 标关键音效起点。
- sync_events 分别写 audio_t 和 visual_t，不把两个时间强行取成一样。audio_event 为 beat、drop、speech、sfx、music_change。visual_event 为 cut、action、light、text、camera、lips、other。一次灯光卡点不等于一次切镜。
- constraints 只供复刻使用。required_assets 写必须提供的资产，continuous 和 lipsync 分别写必须连续生成和需要口型同步的区间。无硬约束写空数组。
