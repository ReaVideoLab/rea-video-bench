# Worked example: cucumber slicing / 完整示例：切黄瓜

One of the 17 benchmark videos with every intermediate file, so you can see what is compared. The clip itself is not included; its [source page](https://weixin.qq.com/sph/AtbTG7sw3M) is.

17 条里的一条，中间文件都在，可以看清到底拿什么比什么。原片不在仓库里，见[出处](https://weixin.qq.com/sph/AtbTG7sw3M)。

| File | What it is | 内容 |
| :--- | :--- | :--- |
| `answers/*/<model>.md` | The model's answer, unedited | 模型的原始答卷 |
| `truth/*.yaml` | The reference, written by Claude Fable 5.2, not checked by a person | 标答，Claude Fable 5.2 写的，没有人工复核 |
| `judged/*/<model>.pred.yaml` | The answer transcribed into the reference's fields | 判官按标答字段转写的答卷 |
| `judged/*/<model>.extras.md` | What the judge left out, and why | 判官没收进去的内容和原因 |

Rescore it from the repository root. No model is called. 在仓库根目录重新打分，不调用模型：

```bash
.venv/bin/python scripts/aggregate.py examples/cucumber -o out/cucumber.json
```

Expected totals / 应得总分：GPT **86.96**, Gemini **93.68**, Opus **87.45**.
