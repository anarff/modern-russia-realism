# 复检与盲读

自动测试关注机械错误。真实写作效果需要同题对照。先定义希望发现的差异，再看输出。

## 离线复现

```sh
python -m unittest discover -s tests -v
python scripts/bench.py
```

bench 对同一批材料比较两个查询范围，展示漏掉的证据与误命中。它使用手工标注的小样本，检验检索范围，不评模型文笔。

## 文字评测

[题库](../evals/cases.json)每项含 id、prompt、criterion。生成时只给模型 prompt，保留 criterion 给评阅者。独立会话中用同一模型、同一证据、相同工具权限和相近的时间预算分别跑无技能与有技能两组。也可比较两个版本。不要在共享上下文中伪装独立实验。公开题不能充当未见过的题。正式验收另从保留样本抽题，不要提前编进案例库。

将两组真实回答分别保存为 UTF-8 JSON 对象，键为题目 id，值为完整回答。不要包含组名和模型自述。把题库、回答和结果放在本地私有目录。

```sh
python scripts/blind.py blind evals/cases.json ../first.json ../second.json ../trial-01
python scripts/blind.py score ../trial-01
```

第一条命令会逐题随机打乱两组，生成 review.txt、scores.json 与 key.json。评阅者只读前两份，先在 scores.json 每项填 choice 和 why，再执行第二条。choice 可为 A、B、tie、reject（两份均不合格）。若可能，让另一人保管 key.json。这里是流程上的遮名，不是安全隔离。

评语要指出一处具体表达或证据。事实倒置、伪造引文、破坏作者原句、把推测当成材料结论应独立标出，不用文采冲抵。若两稿均可取，问哪份更愿意继续读下去，理由是什么。若差异源于材料权限或模型不同，重做对照。保存两版文件、时间成本和失败案例，等样本足够再谈提升。
