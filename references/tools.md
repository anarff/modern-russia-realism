# 离线研究工具手册

Python 3.10+ 标准库。以下命令在仓库根目录运行，数据库路径示例位于上一级。请换成自己的新文件名。路径有空格时加引号。不要打开来源不明的数据库、清单或文稿。清单能指定本机文件，确认指向预期材料再运行。

## 从一个问题找到它的证据

```sh
python scripts/archive.py build ../demo.sqlite examples/pushkin.json
python scripts/archive.py verify ../demo.sqlite
python scripts/archive.py claims ../demo.sqlite replace
python scripts/archive.py claims ../demo.sqlite 法令 --also 总统令 --also указ
python scripts/archive.py search ../demo.sqlite ШУТЛИВО --context 1
python scripts/archive.py stats ../demo.sqlite
```

第一条创建新快照。其余命令只读，每次用 SHA-256 核验清单和清单中所有 documents 文件。若版本改变，先辨认用户改动，再更新本地清单中明确锁定的摘要，用新文件名重建。不自动回滚，不覆盖旧库。verify 不检查网络资源，也不能证明史料为真。

## 组织自己的清单

将清单及原稿留在仓库之外。使用 UTF-8 JSON，可仿照 [示例](../examples/pushkin.json) 或从这份最小清单开始。

```json
{
  "documents": [
    {"id":"earlier","role":"前稿","path":"初稿.md","format":"markdown","stop_before":["## 资料脚注"]},
    {"id":"current","role":"当前底稿","path":"现稿.docx","format":"docx","mark":"0066CC"}
  ]
}
```

path 相对清单解析，也可使用绝对路径。可选 sha256 为小写十六进制文件哈希。first 和 last 为两端都包含的原件编号，空行虽不入库，行号不重新编排。同一文件不要重复登记。每个源文件及解压后的正文 XML 上限各 32 MiB，面向小型本地项目，建库时先在内存中校验。

| format | 编号与限制 |
|---|---|
| text、markdown | 从 1 起的原行号。可设 stop_before 前缀数组。Markdown 只粗分标题、引注行和正文，不能直接计作口播字数 |
| records | JSON 数组，每项须有非空 text，返回从 1 起的记录序号。适合已有字幕时间轴，非自动听辨 |
| docx | Word 主文档 XML 中的段落顺序，含表格内段落。只读显式 RGB 字色，不解析主题色、脚注正文、批注或最终版面。遇增删修订、移动或文本框停止。复杂文稿先在副本中确认显示内容 |

```sh
python scripts/archive.py search ../my.sqlite 选择 --doc current --marked --context 1
python scripts/archive.py marks ../my.sqlite
python scripts/archive.py diff ../my.sqlite earlier current
python scripts/archive.py diff ../my.sqlite earlier current --reading
python scripts/archive.py profile ../my.sqlite current 4 364
python scripts/archive.py citations ../my.sqlite current 4 364 366
```

- search 用 Unicode NFKC 和大小写折叠做子串匹配，默认返回前 10 条，--limit 可调整，--context 取相邻 0 到 5 条。中文不用分词，俄文不自动变格。--marked 限定含标记的段落，命中的词本身未必带色。无语义模型，未命中不说明原文没有相关内容。
- marks 的 spans 是原段落内从零起、左闭右开的字符区间，按 Python 字符计数。先检查颜色说明本身是否被标色。缺少颜色不能推断作者从未修改。导出皆含原文，注意保存位置。
- diff 以非空记录序列对齐并保留原文。--reading 在匹配时略去空白、行首标题符号及形似脚注的 [1] 和 [^a]，用于找大段变化，不用于逐字保护。换行或分段不同会放大差异。两稿的不同不能证明谁改了字。
- citations 的三个数字分别是正文首段、末段和书目起始段，必须按本文件调整。识别独立的 [1][2] 标记和行首 [1] 书目项，其他方括号列入 unparsed。unresolved 为正文找不到定义，unused 为书目未直接引用，duplicate 为重复定义。未直接引用可能是编辑说明。只查结构，不自动删改。
- profile 按原件编号的闭区间提取问句、标色记录位置和中文句段中位长度，便于回读。忽略识别出的 Markdown 标题、注释、空白及形似脚注的标记，以中文句末标点、问号、感叹号、省略号和记录边界粗分。英文句点、对话、多行合句、Word 标题可能影响数值。不同格式不要直接比较，不据此推定作者意图或规定句长。
- stats 是入库记录与字符数，含注释和符号，跨版本存在重复。

## 证据记录

documents、sources、claims 可独立提供。每组 id 唯一。sources 的 origin 由研究者给同一原始出处指定相同标识。title 写材料、形成日期和定位，locator 写链接、档号或页码。工具不下载来源。

claims 包含 id、statement、status。reported 表示有材料记载，至少应有一个 supports；inference 为推论，open 为待查问题，两者都要写 gap；judgment 表示价值判断。links 的每项填写 source、stance、note，方向取 supports、challenges 或 context。同一来源对一条主张只登记一次，复杂主张拆开写。support_origins 只统计支持方的来源组，来源独立性仍需人工核实。

claims 可重复指定 --also 补充检索词，按“任一命中”返回。检索命中的译法不一定具有相同法律含义，仍须逐条审读。

数据库是派生快照。没有加密，不要提交或分享。命令本身不上传资料；如果把输出提供给在线模型，仍需遵守材料授权。
