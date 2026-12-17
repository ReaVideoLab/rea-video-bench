<p align="center">
  <a href="README.md">English</a>　 /　 <strong>简体中文</strong>
</p>

<a href="https://reavideobench.org/zh"><img src="docs/assets/hero-zh.jpg" width="100%" alt="ReaVideo Bench 首页：把一条视频丢给 AI，它能帮你拆出什么？右侧总榜上 GPT 和 Gemini 并列第一。"></a>

**ReaVideo Bench 评测 AI 拆解视频的能力。** 给模型一条成片，看它能不能说清怎么切、怎么拍、谁做了什么、声音卡在哪里。

<p align="center">
  <a href="#总榜">总榜</a>　 ·　 <a href="#分榜">分榜</a>　 ·　 <a href="https://reavideobench.org/zh">按视频类型选模型 ↗</a>　 ·　 <a href="https://reavideobench.org/zh#reel/6">看片段点评 ↗</a>　 ·　 <a href="#运行打分器">运行打分器</a>
</p>

## 总榜

| 排名 | 模型 | 总分 | 单片第一 | 领先较稳定的项目 |
| :---: | :--- | ---: | ---: | :--- |
| 并列 1 | GPT 6.3 Astra | **86.5** | 8 / 17 | 动作、人物和道具 |
| 并列 1 | Gemini 4 Neon | **85.2** | 6 / 17 | 景别和运镜 |
| 3 | Opus 5.5 | **81.9** | 3 / 17 | – |

满分 100，共 17 条视频。“领先较稳定”指对另外两家的 95% 分差区间都不含 0，其余项目的最高分只是均分最高。

**GPT 和 Gemini 并列第一。** GPT 高 1.30 分，区间 −2.11 至 4.69。不算动作这一项，Gemini 会排到第一。

> **首轮试评，v0.12**　每家每条只跑一次。标答由 Claude Fable 5.2 写成，没有人工复核。作为参照，不看视频、每 3 秒切一刀的答卷得 19.0 分。

## 分榜

每行最高分加粗。

### 按视频类型

| 视频类型 | 条数 | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| [口播、带货和教程](https://reavideobench.org/zh#use/talk) | 5 | **89.2** | 83.7 | 81.5 |
| [卡点、变装和 MV](https://reavideobench.org/zh#use/beat) | 4 | 82.7 | **83.3** | 75.3 |
| [剧情广告和漫剧](https://reavideobench.org/zh#use/story) | 2 | **88.8** | 85.4 | 85.4 |
| [动画、三维和科普](https://reavideobench.org/zh#use/anim) | 4 | 86.1 | **87.8** | 84.3 |
| [动作挑战和魔术](https://reavideobench.org/zh#use/action) | 2 | 85.4 | **87.8** | 87.3 |

点类型名看三家的分镜表。每类只有 2 至 5 条，结论只代表这批样本。

### 按拆解能力

| 能力 | 权重 | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| 动作和操作步骤 | 15% | **88.2** | 74.9 | 70.8 |
| 分镜和切点 | 15% | 84.0 | **88.4** | 82.7 |
| 景别和运镜 | 15% | 72.6 | **80.7** | 73.6 |
| 画面形式（写实、动画、图文） | 15% | **97.0** | 94.9 | 94.0 |
| 故事结构 | 10% | 87.3 | 88.5 | **88.8** |
| 人物和道具 | 10% | **96.3** | 92.0 | 93.7 |
| 字幕和花字 | 8% | **95.7** | 91.6 | 89.8 |
| 人声和配乐 | 7% | 89.4 | **90.0** | 83.2 |
| 音乐卡点 | 5% | **58.6** | 53.8 | 49.3 |

音乐卡点三家都不到 60 分，剪辑时要回听原声。

“画面形式”不考能不能认出 AI 视频。这件事单独看，不计入总分，只用 6 条有作者或发布方说明的视频：

| 作者或发布方的说明 | GPT | Gemini | Opus |
| :--- | :---: | :---: | :---: |
| AI 生成（作者打了 #aigc） | 没下判断 | 认出 | 认出 73% |
| 数字人片段由 AI 生成 | 没下判断 | 认出 87% | 没下判断 |
| 实拍口播，口型经 AI 加工 | 没下判断 | 没认对 | 没下判断 |
| 二维动画 | 认出 | 认出 | 没下判断 |
| 实物定格拍摄 | 认出 | 认出 | 没认对 |
| 影视素材混剪 | 没下判断 | 认出 85% | 没下判断 |
| **认出的条数** | **2 / 6** | **5 / 6** | **1 / 6** |

提示词要求依据不足时写未知，所以没下判断不等于认错。

<details>
<summary><strong>按制作方式</strong></summary>

| 制作方式 | 条数 | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| 实拍 | 4 | **89.6** | 88.9 | 85.8 |
| AI 生成 | 4 | 81.6 | **82.9** | 76.7 |
| 实拍和 AI 混合 | 3 | **89.3** | 81.3 | 79.9 |
| 动画和渲染 | 4 | 86.3 | **87.7** | 84.3 |
| 二次剪辑 | 2 | **87.0** | 82.8 | 83.6 |

</details>

<details>
<summary><strong>每条视频的得分热力图</strong></summary>

[![17 条视频在九个维度上的三家均分热力图，横线表示该项未计分。](docs/assets/bench-overview.jpg)](https://reavideobench.org/zh#guide)

每格是三家均分，横线表示未计分。[在网站上看单个模型和明细 ↗](https://reavideobench.org/zh#guide)

</details>

## 看两个例子

| 猫爪一抬，切了几刀？ | 重拍之后多久，列车入画？ |
| :---: | :---: |
| [![猫咪举爪的 1.5 秒里，合成标答标出 1 次硬切，GPT 标出 0 次，Gemini 1 次，Opus 4 次。](docs/assets/cat-cuts-zh.gif)](https://reavideobench.org/zh#reel/6) | [![重拍到列车入画，合成标答间隔 290 毫秒，GPT 270 毫秒，Gemini 320 毫秒，Opus 70 毫秒。](docs/assets/train-sync-zh.gif)](https://reavideobench.org/zh#reel/1) |
| 标答 1 刀。Gemini 对了，GPT 漏掉，Opus 标了 4 刀。 | 标答 290 毫秒。GPT 和 Gemini 接近，Opus 只有 70 毫秒。 |

点动图可以听原声、逐帧对比。

## 怎么评

1. **盲测。** 三家拿到同一条带原声的匿名视频和[同一份提示词](docs/prompts/baseline.md)，不能联网。
2. **出标答。** Claude Fable 5.2 对照原片和工具测量写出标答。
3. **打分。** 判官把答卷转成结构化记录，[打分器](scripts/scoring.py)逐项比对，按权重合成总分。

<details>
<summary><strong>分差区间、运行配置与局限</strong></summary>

| 总分之差 | 分差 | 95% 配对重采样区间 |
| :--- | ---: | ---: |
| GPT − Gemini | +1.30 | [−2.11, 4.69] |
| GPT − Opus | +4.61 | [2.10, 7.24] |
| Gemini − Opus | +3.31 | [0.65, 6.13] |

- 区间按视频配对重采样 1,000 次得到，没有测同一模型重复运行的波动。任一维度的权重上下调 20%，顺序不变，但这不代表第一名稳：去掉动作这一项，Gemini 就排到前面。
- 459 项中有 450 项计分。两条视频没有文字包装，一条无法核实音画时差。
- GPT、Gemini 和 Opus 分别通过 Codex CLI、Antigravity CLI 和 Claude Code 运行，推理强度均为 medium。数字人原片超过 Antigravity 的输入上限，Gemini 用的是重编码版本，分辨率、帧率、时长和音轨不变。
- 标答的候选来自参评模型自己的答卷，写标答和转写答卷的又是同一个模型 Claude Fable 5.2，分数里可能有一部分是“写得像不像 Fable”。它和 Opus 同一家厂商，还没有换裁判对照过。
- 三份答卷重复判分，总分相差 0.3、1.6 和 3.3 分，摊到 17 条的均分上，两家之差约有 ±1 分的波动。区间已经包含这部分波动，不包含裁判自身的偏好。
- 这批答卷没有附事实表，切点、音效等全部字段都由判官转写。

</details>

完整数字见 [v0.12 评测结果](docs/results.md)，视频出处见[清单](manifests/eval.yaml)。

## 测自己的视频和模型

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run.py my_video.mp4 --models gpt,opus -o out/my-test
```

跑完在 `out/my-test/report.md` 看分数表，答卷、标答和判分记录都在同一个文件夹。命令会先列出要调用几次模型，确认后才开始。

- **要准备的：** FFmpeg，以及所选模型的命令行工具，登录好。默认由 Claude Fable 5.2 通过 Claude Code 出标答和判分，运行时不弹权限确认，来路不明的视频请放在容器里测。
- **换别的模型：** 在 [`agents.yaml`](agents.yaml) 里加一条调用命令。没有命令行工具的模型，把[提示词](docs/prompts/baseline.md)和[事实表格式](docs/prompts/facts.md)一起发给它，拿到答卷后加 `--answer mymodel=answer.md`。
- **知道怎么做的：** 作者讲过制作方式的视频，用 `--evidence "……"` 告诉裁判，标答会用上。
- **花费：** 我们拿一条 15 秒、24 个镜头的视频测三家，用了 27 分钟。裁判花了 15.44 美元，其中标答 3.85，每份答卷判分 3.41 到 4.28。模型答题的费用另算。
- **接着跑：** 中途失败，或者想再加一个模型，用同一个输出文件夹再跑一次，做完的步骤不会重来。
- **分数怎么看：** 只能比较这几个模型在你这批视频上的表现，不能和上面的榜单比。标答是 AI 写的，没有人复核过，分差小的时候先看看标答。

[看一条视频的全部文件](examples/cucumber)：三份答卷、标答和判分记录。

## 欢迎补充案例和类型

欢迎推荐新的测试视频，也欢迎提出新的视频类型。现在每种制作方式只有一条视频，同类型再补一条也有用。歌词视频、鬼畜、纯录屏教程这些类型还没有。

[推荐一条视频 ↗](https://github.com/ReaVideoLab/rea-video-bench/issues/new?template=suggest-video.yml)，写上公开链接、怎么做出来的、模型可能在哪里看错就行，不用自己写标答。10 到 60 秒的短视频最合适。作者讲过制作过程的话，请一起附上。

## 运行打分器

在仓库根目录使用 Python 3.10 或更高版本，直接用自带的 YAML 样例验证打分器。无需下载视频或配置 API 密钥。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/bench.py validate
.venv/bin/python scripts/bench.py score \
  --truth tests/fixtures/pilot.yaml \
  --prediction tests/fixtures/prediction.yaml
```

预期总分 **93.09 / 100**。命令接收[结构化标注](tests/fixtures/prediction.yaml)。复现完整试评还需要原片与运行记录。

<details>
<summary><strong>自测、覆盖检查和导出盲测输入</strong></summary>

```bash
.venv/bin/python -m unittest discover -s tests
.venv/bin/python scripts/bench.py coverage
.venv/bin/python scripts/bench.py score --truth tests/fixtures/pilot.yaml --prediction tests/fixtures/pilot.yaml
```

同一份样例和自己比较应得 **100** 分。`coverage` 显示清单和标答的准备进度，交互网站的「计分覆盖」显示本轮实际计分数量。

有 FFmpeg 和原片时，导出到新目录，只把生成的 `inputs/` 文件夹交给模型。

```bash
.venv/bin/python scripts/bench.py blind -o out/blind-demo --only ai_motion_transfer_cat
```

可控题的答案由生成脚本写出，不需要判官。每条 6 秒，组合了已知的硬切、叠化、镜内闪白或变速，以及有偏移的提示音和画面文字。把 `inputs/` 和 `prompt.md` 交给模型，每条答卷存成 `<片名>.md` 或 `<片名>.json`。

```bash
.venv/bin/python scripts/constructed.py build out/constructed-demo --synthetic
.venv/bin/python scripts/constructed.py score out/constructed-demo out/answers/my-agent
```

`--synthetic` 用 FFmpeg 现画素材，能测切点、变速、文字、声音和音画同步，测不了制作方式。用真实素材出题需要原始视频，仓库里没有。

对出标答的模型自己的答卷，把 `score` 换成 `calibrate`。结果传给 `scripts/aggregate.py --calibration`，会标出这个模型出的标答在哪些维度还不可靠。

</details>

## 参考资料

<details>
<summary><strong>仓库结构</strong></summary>

| | |
| :--- | :--- |
| `scripts/` | 评测和打分，入口是 `run.py` |
| `manifests/` | 17 条视频的清单、出处和标签 |
| `schema/` | 标答和预测的格式 |
| `docs/` | 流程、评分规则、提示词和结果 |
| `site/` | 网站：`src/` 页面，`data/` 分数，`tools/` 生成脚本 |
| `examples/` `tests/` | 完整示例和测试 |

</details>

[评测流程](docs/protocol.md) · [评分规范](docs/eval.md) · [标签定义](docs/taxonomy.md) · [标注规则](docs/annotation.md) · [17 条逐片报告](docs/results.md)

<details>
<summary><strong>引用 ReaVideo Bench</strong></summary>

```bibtex
@misc{rea-video-bench,
  title = {ReaVideo Bench: Evaluating How Well Models Explain How a Video Was Made},
  howpublished = {\url{https://github.com/ReaVideoLab/rea-video-bench}},
  year = {2026}
}
```

</details>

清单和脚本采用 [Apache 2.0 许可证](LICENSE)。项目提供标注和用于点评的短片段，画面与音频的权利归原权利人所有。收录不代表原作者认可本项目。

如发现错误，请[提交 issue](https://github.com/ReaVideoLab/rea-video-bench/issues)，注明条目 ID、时间点和依据。原作者如希望移除作品，提供条目 ID 或原链接即可。
