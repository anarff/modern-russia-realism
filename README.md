# 现俄研 · 历史现实主义

**历史研究与中文纪实写作的 Agent Skill，附可独立运行的离线工具。**

一个总统在五月签署法令，六月又在会上建议给同一位诗人的生日放一天假。两件事听起来几乎一样。翻到五月的条文，里面规定的是纪念。到了六月，问题变成了谁可以不去上班。

这个项目关心的，正是这一步之差。史料能支持我们把故事讲到哪里？怎样让观众听懂一场政治交锋，又给人物留下当时尚未确定的未来？

[阅读技能](SKILL.md) · [查阅史料案例](references/inquiry.md) · [复检提示](references/review.md) · [工具手册](references/tools.md) · [评测方法](references/evaluation.md)

## 可以直接试的三个问题

> 用 $modern-russia-realism 审读我关于普希金纪念日的段落。按日期核查法令、媒体报道和后来解释。指出哪一处只需改一个动词就能让判断更准确。

> 用 $modern-russia-realism 比较这两稿。保留我改过的文字。指出哪些地方把人物当时不知道的结果提前写进了他的动机。

> 用 $modern-russia-realism 通读全稿。找出一句删掉后事实没有变化、读者却更难看懂人物关系的讽刺，说明理由。如果没有这样的句子，不要硬找。

## 一个可以复核的例子

[1997 年 5 月 21 日第 506 号总统令第 1 条](https://legalacts.ru/doc/ukaz-prezidenta-rf-ot-21051997-n-506/)与[6 月 7 日《生意人报》的会议报道](https://www.kommersant.ru/doc/179062)放在一起读。记者记下丘拜斯的玩笑和叶利钦的回应。读者能据此听见双方交锋。若要说政府已经决定拿一个节日替代另一个，仍欠一份能证明决定的材料。

以下命令用 Python 3.10+ 标准库运行。无须密钥、模型服务或额外包。在仓库根目录执行，使用一个尚不存在的库文件名。

```sh
python scripts/archive.py build ../demo.sqlite examples/pushkin.json
python scripts/archive.py claims ../demo.sqlite replace
python scripts/archive.py search ../demo.sqlite ШУТЛИВО --context 1
python scripts/bench.py
python -m unittest discover -s tests -v
```

预期能在 search 结果中看见 notes 第 2 条及相邻记录。在 claims 结果中，replace 是待查问题，有一条背景证据和一条质疑证据。重新建库请换文件名。纯文本创作方法不依赖 Python。

## 使用与安装

把本仓库作为一个完整的技能目录放在目标项目的 `.agents/skills/modern-russia-realism/` 下，确保其下直接有 SKILL.md。也可只阅读各篇手册。已有同名目录时先比对版本，避免覆盖本地改动。不同客户端的发现方式参见 [OpenAI 技能说明](https://developers.openai.com/codex/skills/)和 [Agent Skills 标准](https://agentskills.io/specification)。

```sh
git clone https://github.com/anarff/modern-russia-realism.git .agents/skills/modern-russia-realism
```

| 想解决的问题 | 从哪里开始 |
| --- | --- |
| 人物为什么这样做，还有哪些现实选择 | [思想与史料辨析](references/inquiry.md) |
| 如何写反讽、复现和信仰冲突 | [案例与辨析](references/cases.md) |
| 怎样面对作者和编辑之间的分歧 | [创作与复检](references/review.md) |
| 检索中俄文、查证据、对照两稿、定位标色、核书目 | [离线工具](references/tools.md) |
| 比较启用前后两组实际回答 | [盲读与测试](references/evaluation.md) |

## 试验与局限

仓库内有 8 个检索问题，人工列出 9 个预期关联。只查主张文本命中 3 个，加入出处和证据备注命中 8 个。扩大“法令”的检索词后命中 9 个。最后一步针对已发现的漏项优化，属于回归测试。题目、标注和补充词都在 [bench.py](scripts/bench.py) 里，不能用这个数字推断其他材料上的表现。

另附 6 个编辑测试题。盲读程序打乱现成的两组回答并汇总读者选择，不生成答案，也不替人决定作品好坏。未提供模型优劣排名。

## 材料边界

研究方法有明确的历史唯物主义与共产主义立场。可争论的解释留给证据和具体作品，写作结构由材料决定。仓库提供原创方法、公开来源和教学练习。实际私人文稿、作者修订记录和本地数据库不随包提供。

脚本不联网。请将自己的语料清单、数据库和评测结果放在仓库以外。SQLite 快照包含完整文本和源文件路径。终端输出也可能含原文。把内容交给在线服务前请单独检查授权。
