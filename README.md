<p align="center">
  <strong>English</strong>　 /　 <a href="README.zh-CN.md">简体中文</a>
</p>

<a href="https://reavideobench.org/"><img src="docs/assets/hero-en.jpg" width="100%" alt="ReaVideo Bench home page: how well can AI break down a video? The overall board shows GPT and Gemini sharing first place."></a>

**ReaVideo Bench** tests how well AI can take a finished video apart: where it cuts, how it was shot, who does what, and which sound lands on which frame.

<p align="center">
  <a href="#overall-leaderboard">Overall</a>　 ·　 <a href="#leaderboards-by-category">By category</a>　 ·　 <a href="https://reavideobench.org/">Pick a model by video type ↗</a>　 ·　 <a href="https://reavideobench.org/#reel/6">Clip reviews ↗</a>　 ·　 <a href="#run-the-scorer">Run the scorer</a>
</p>

## Overall leaderboard

| Rank | Model | Score | Best on | Steady lead in |
| :---: | :--- | ---: | ---: | :--- |
| 1= | GPT 6.3 Astra | **86.5** | 8 of 17 videos | Actions, people and props |
| 1= | Gemini 4 Neon | **85.2** | 6 of 17 videos | Framing and camera moves |
| 3 | Opus 5.5 | **81.9** | 3 of 17 videos | – |

Out of 100, over 17 videos. “Steady lead” means ahead of both others with a 95% interval that excludes 0. Elsewhere the highest score is only the highest average.

**GPT and Gemini share first place.** GPT is 1.30 points ahead, and the interval runs from −2.11 to 4.69. Without the actions dimension, Gemini would rank first.

> **Pilot, scored with v0.12**　One run per model and video. An AI, Claude Fable 5.2, wrote the reference and no human has reviewed it. For scale, an answer that cuts every three seconds without watching scores 19.0.

## Leaderboards by category

The highest score in each row is bold.

### By video type

| Video type | Videos | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| [Talking head, product and tutorial](https://reavideobench.org/#use/talk) | 5 | **89.2** | 83.7 | 81.5 |
| [Beat edits, outfit changes and MVs](https://reavideobench.org/#use/beat) | 4 | 82.7 | **83.3** | 75.3 |
| [Story ads and motion comics](https://reavideobench.org/#use/story) | 2 | **88.8** | 85.4 | 85.4 |
| [Animation, 3D and explainers](https://reavideobench.org/#use/anim) | 4 | 86.1 | **87.8** | 84.3 |
| [Action challenges and magic](https://reavideobench.org/#use/action) | 2 | 85.4 | **87.8** | 87.3 |

Select a type to see each model's shot list. With only 2 to 5 videos per type, results describe this sample only.

### By skill

| Skill | Weight | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| Actions and steps | 15% | **88.2** | 74.9 | 70.8 |
| Shots and cuts | 15% | 84.0 | **88.4** | 82.7 |
| Framing and camera moves | 15% | 72.6 | **80.7** | 73.6 |
| Visual form (realistic, animated, graphic) | 15% | **97.0** | 94.9 | 94.0 |
| Story structure | 10% | 87.3 | 88.5 | **88.8** |
| People and props | 10% | **96.3** | 92.0 | 93.7 |
| Captions and text graphics | 8% | **95.7** | 91.6 | 89.8 |
| Voice and music | 7% | 89.4 | **90.0** | 83.2 |
| Beat sync | 5% | **58.6** | 53.8 | 49.3 |

All three score below 60 on beat sync. Check the timing by ear before you cut.

“Visual form” does not test whether a model can spot AI video. That is reported apart from the score, on the six videos whose makers explained how they were made:

| What the maker says | GPT | Gemini | Opus |
| :--- | :---: | :---: | :---: |
| AI-generated, tagged by the creator | No call | Yes | 73% of the time |
| AI-generated presenter shots | No call | 87% of the time | No call |
| Live action with AI lip sync | No call | Wrong | No call |
| 2D animation | Yes | Yes | No call |
| Stop motion with real objects | Yes | Yes | Wrong |
| Edit of film footage | No call | 85% of the time | No call |
| **Recognized** | **2 / 6** | **5 / 6** | **1 / 6** |

The prompt asks for “unknown” when the evidence is thin, so “no call” is not a mistake.

<details>
<summary><strong>By production method</strong></summary>

| Production method | Videos | GPT | Gemini | Opus |
| :--- | ---: | ---: | ---: | ---: |
| Live action | 4 | **89.6** | 88.9 | 85.8 |
| AI-generated | 4 | 81.6 | **82.9** | 76.7 |
| Live action + AI | 3 | **89.3** | 81.3 | 79.9 |
| Animation and rendering | 4 | 86.3 | **87.7** | 84.3 |
| Re-edits | 2 | **87.0** | 82.8 | 83.6 |

</details>

<details>
<summary><strong>Heatmap of every video</strong></summary>

[![Heatmap of mean scores for 17 videos across nine dimensions. A dash marks an item that was not scored.](docs/assets/bench-overview-en.jpg)](https://reavideobench.org/#guide)

Each cell averages the three models. A dash means not scored. [See single models and details on the site ↗](https://reavideobench.org/#guide)

</details>

## Two examples

| One paw up. How many cuts? | How long from beat to train? |
| :---: | :---: |
| [![A dancing cat raises a paw. In 1.5 seconds the reference marks one hard cut, GPT none, Gemini one and Opus four.](docs/assets/cat-cuts.gif)](https://reavideobench.org/#reel/6) | [![The train enters 290 ms after the downbeat in the reference. GPT gives 270 ms, Gemini 320 ms and Opus 70 ms.](docs/assets/train-sync.gif)](https://reavideobench.org/#reel/1) |
| Reference: one. Gemini matches, GPT misses it, Opus marks four. | Reference: 290 ms. GPT and Gemini are close, Opus says 70 ms. |

Select a GIF to hear the original sound and compare frames.

## How it works

1. **Blind test.** Each model gets the same anonymized video with sound and the [same prompt](docs/prompts/baseline.md), without web access.
2. **Reference.** Claude Fable 5.2 writes the reference from the footage and tool measurements.
3. **Scoring.** A judge turns each answer into a structured record. The [scorer](scripts/scoring.py) compares it with the reference item by item and weights the results.

<details>
<summary><strong>Score intervals, setup and limitations</strong></summary>

| Difference in overall score | Points | 95% paired bootstrap interval |
| :--- | ---: | ---: |
| GPT − Gemini | +1.30 | [−2.11, 4.69] |
| GPT − Opus | +4.61 | [2.10, 7.24] |
| Gemini − Opus | +3.31 | [0.65, 6.13] |

- Intervals come from 1,000 paired resamples of the videos. We did not measure run-to-run variation. Changing any single weight by ±20% leaves the order unchanged, but that does not make first place safe: dropping the actions dimension puts Gemini ahead.
- 450 of 459 items were scored. Two videos have no text overlays, and the audio offset in one could not be verified.
- GPT ran in Codex CLI, Gemini in Antigravity CLI and Opus in Claude Code, all at medium reasoning effort. The virtual-presenter video exceeded Antigravity's input limit, so Gemini received a re-encode with the same resolution, frame rate, duration and audio.
- The reference draws on the models' own answers, and one model, Claude Fable 5.2, both writes it and structures the answers. Part of the score may therefore reward sounding like Fable, which also shares a provider with Opus. No second referee has been tried.
- Three answers were judged twice and their totals moved by 0.3, 1.6 and 3.3 points. Averaged over 17 videos that is about ±1 point between two models. The intervals include this noise, but not a bias of the referee.
- These answers carry no facts table, so the judge transcribed every field, cuts and sounds included.

</details>

See the [v0.12 results](docs/results.md) (Chinese) for all numbers and the [manifest](manifests/eval.yaml) for video sources.

## Test your own videos and models

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run.py my_video.mp4 --models gpt,opus -o out/my-test
```

You get a score table in `out/my-test/report.md`, next to the answers, the reference and the judgments. The command shows how many model calls it will make and asks before it starts.

- **You need** FFmpeg and the command line tools of the models you use, signed in. The referee is Claude Fable 5.2 through Claude Code by default. It runs without permission prompts, so use a container for videos you do not trust.
- **Other models.** Add a command to [`agents.yaml`](agents.yaml). If your model has no command line tool, give it the [prompt](docs/prompts/baseline.md) followed by the [facts table format](docs/prompts/facts.md), save the answer and pass `--answer mymodel=answer.md`.
- **Known origin.** If the creator has said how a video was made, pass it with `--evidence "..."` so the reference can use it.
- **Cost.** Our test with a 15-second, 24-shot clip and three models took 27 minutes. The referee cost $15.44: $3.85 for the reference and $3.41 to $4.28 per judgment. Answers are billed separately by each provider.
- **Continue or extend.** Run the same command again after a failure, or with another model. Finished steps are kept.
- **What the scores mean.** They compare models on your videos only, not with the leaderboard above. Nobody has checked the AI-written reference, so read it before trusting a small gap.

[See every file of one scored video](examples/cucumber): the three answers, the reference and the judgments.

## Suggest a video or a type

New test cases and new types of video are welcome. Each production method has only one video so far, so a second example of an existing type helps too. Lyric videos, remix edits and pure screen recordings are among the types still missing.

[Suggest a video ↗](https://github.com/ReaVideoLab/rea-video-bench/issues/new?template=suggest-video.yml) with a public link, how it was made and what a model might get wrong. You do not need to write a reference. Short clips of 10 to 60 seconds work best. If the creator has explained how it was made, include that.

## Run the scorer

From the repository root, use Python 3.10+ to score the included YAML example. No video download or API key is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/bench.py validate
.venv/bin/python scripts/bench.py score \
  --truth tests/fixtures/pilot.yaml \
  --prediction tests/fixtures/prediction.yaml
```

Expected total **93.09 / 100**. The command takes [structured annotations](tests/fixtures/prediction.yaml). Reproducing the full pilot also requires the source clips and run records.

<details>
<summary><strong>Tests, coverage and blind evaluation</strong></summary>

```bash
.venv/bin/python -m unittest discover -s tests
.venv/bin/python scripts/bench.py coverage
.venv/bin/python scripts/bench.py score --truth tests/fixtures/pilot.yaml --prediction tests/fixtures/pilot.yaml
```

The self-comparison should score **100**. The coverage command reports manifest and annotation readiness. The interactive dashboard reports how many items were scored.

With FFmpeg and the original media available, export to a fresh directory. Give the agent only the generated `inputs/` folder.

```bash
.venv/bin/python scripts/bench.py blind -o out/blind-demo --only ai_motion_transfer_cat
```

Constructed clips have answers written by the generator, so they need no judge. Each 6-second clip combines a known cut, dissolve, in-shot flash or speed change with offset sound cues and on-screen text. Give an agent `inputs/` and `prompt.md`, and save each answer as `<clip>.md` or `<clip>.json`.

```bash
.venv/bin/python scripts/constructed.py build out/constructed-demo --synthetic
.venv/bin/python scripts/constructed.py score out/constructed-demo out/answers/my-agent
```

`--synthetic` draws the footage with FFmpeg. These clips test cuts, speed, text, sound and sync, but not production methods. Clips built from real footage need source files that are not in the repository.

Run `calibrate` instead of `score` on the reference model's own answers. Pass the result to `scripts/aggregate.py --calibration` to flag dimensions where that model's references are not yet reliable.

</details>

## Reference

<details>
<summary><strong>Repository layout</strong></summary>

| | |
| :--- | :--- |
| `scripts/` | Run and score the benchmark. Start with `run.py` |
| `manifests/` | The 17 videos, their sources and tags |
| `schema/` | Formats for references and predictions |
| `docs/` | Protocol, scoring rules, prompts and results |
| `site/` | The website: `src/` pages, `data/` scores, `tools/` generators |
| `examples/` `tests/` | A worked example and the tests |

</details>

In Chinese: [protocol](docs/protocol.md) · [scoring specification](docs/eval.md) · [taxonomy](docs/taxonomy.md) · [annotation guide](docs/annotation.md) · [per-video report, all 17 videos](docs/results.md)

<details>
<summary><strong>Cite ReaVideo Bench</strong></summary>

```bibtex
@misc{rea-video-bench,
  title = {ReaVideo Bench: Evaluating How Well Models Explain How a Video Was Made},
  howpublished = {\url{https://github.com/ReaVideoLab/rea-video-bench}},
  year = {2026}
}
```

</details>

The manifests and scripts use the [Apache 2.0 license](LICENSE). We share annotations and short excerpts for commentary. Rights to the footage and audio remain with their owners. Inclusion does not imply endorsement.

For corrections, [open an issue](https://github.com/ReaVideoLab/rea-video-bench/issues) with the clip ID, timestamp and evidence. Creators can request removal by providing the clip ID or source link.
