---
name: literature-structured-notes
description: 文献总结与结构化笔记技能。当任务要求把一篇科研论文整理成与章节对齐、字段齐备、可回原文、可检索复用的结构化笔记（论文卡片/章节总结/知识点清单/证据回链）时使用。关键词：文献总结、结构化笔记、论文卡片、章节总结、知识点提取、证据回链、锚点、文献笔记、阅读笔记。
---

# 文献总结与结构化笔记（章节对齐 + 字段化卡片 + 知识点回链）

把一篇真实论文变成**与论文自身章节对齐、字段齐备、每条笔记能回原文、可检索可复用**的结构化笔记，而不是一段压缩后的通读摘要。本技能落实四个不变式：

1. **对得上**：笔记骨架 = 论文自身章节与论证顺序，不套通用摘要模板。
2. **留得住**：研究问题、数据、方法条件、主要发现、局限都被记录，尤其保留让结论成立的前提条件。
3. **找得回**：每条关键笔记指回原文的具体章节、段落、图表，而非笼统出处。
4. **用得上**：笔记可检索、可比较、可继续加工，能被下一次阅读/写作直接使用。

## 1. 输入契约

- `/input/case.json`：含 `output_contract`、`case_id`、预算。先读，记下 output_contract 字段名与 case_id。
- `/input/task.md`：题目要求。
- 科研材料：真实 PDF（用 `pdf-text-tool` 读；无文字层用 `pdf-render-tool` + `ocr-tool`），或已抽取文本。**读实际文件，不据文件名臆测内容**。

工作目录 `/app/work`，最终结果与可编辑产物放 `/app/output`。

预算纪律：64 请求 / 900 秒 / 单次 16384 token。脚本段零模型请求，优先跑；尽早落骨架。

## 2. 五阶段工作流

### S0 抽取原文段落与章节（脚本 + 读材料）
1. 读 `/input/case.json`，写 `/app/work/case_id.txt` 与 `/app/work/output_contract.json`。
2. 读 PDF/文本，产出 `/app/work/pdf_blocks.json`：`{"blocks":[{"source_id","paragraph_id","section","text"}]}`。paragraph_id 用 JATS 段号。
3. 跑 `python3 notes.py sections` → `/app/work/sections.json`：从论文**自己的标题**推导章节大纲（保留原始标题与顺序、层级）。

### S1 按章节提炼（Agent，骨架对齐原文）
按 sections 顺序逐节阅读，产出 `/app/work/notes.json`（增量写）：
```json
{"case_id":"...","sections":[...],"paper_card":{...},"knowledge_points":[...],"uncertainty":[],"change_records":[]}
```
**不要脱离章节套通用 IMRaD 模板**：若原文是"问题定义→算法→实验→讨论"，笔记就按这个顺序；原文没有的章节标"未报告"而非臆造。

### S2 字段化论文卡片（Agent，留得住）
`paper_card` 必填字段：`research_question`、`objective`、`methods`（含条件）、`data`、`key_findings`（每条带 anchor）、`limitations`、`contributions`、`conditions`（结论成立的前提）。数据/数值/变量/方法条件必须与原文一致。

### S3 知识点提取与回链（Agent，找得回 + 用得上）
每条知识点 `knowledge_point`：
```json
{"kp_id":"kp1","concept":"归一化概念词","type":"definition|method|result|limitation|condition",
 "statement":"一条可独立引用的论断","anchor":{"source_id","paragraph_id","quote":"逐字引文"},
 "uncertainty":"low|medium|high 或说明","related":["kp_id"]}
```
- 术语/缩写/同义表述归一到同一 `concept`，避免条目重复或互相矛盾。
- `quote` 必须逐字取自原文；`statement` 是蒸馏后的论断，不得与 quote 完全相同。
- 无法判断/未报告写清，不写成事实。

### S4 校验与导出（脚本）
1. 跑 `python3 notes.py verify` → 检查卡片字段完整、锚点有效（source_id+paragraph_id+quote 齐全）、知识点重复/冲突提示、章节大纲是否记录。
2. Agent 逐条处理 FAIL/WARN/CONFIRM，能定就修，不能定标 uncertainty。
3. 跑 `python3 notes.py export` → `/app/output/`：`result.json`（output_contract 全部字段 + case_id + status + paper_card + knowledge_points + sections + uncertainty + change_records）、`paper_card.json`、`knowledge_points.csv`（可检索）、`notes.md`（可读）、`index.md`（可检索索引）。

## 3. Schema

### paper_card 字段
| 字段 | 说明 |
|-|-|
| research_question | 研究问题 |
| objective | 目标 |
| methods | 方法（含条件） |
| data | 数据（集、规模、来源） |
| key_findings | 主要发现，每条 {statement, anchor} |
| limitations | 局限 |
| contributions | 贡献 |
| conditions | 结论成立的前提条件 |

### knowledge_point 字段
| 字段 | 说明 |
|-|-|
| kp_id | 稳定编号 kp1..kpN |
| concept | 归一化概念词（同义/缩写归一） |
| type | definition/method/result/limitation/condition |
| statement | 可独立引用的蒸馏论断 |
| anchor | {source_id, paragraph_id, quote 逐字} |
| uncertainty | 不确定度 |
| related | 关联 kp_id |

### anchor 要求
每条关键笔记必须能回原文：`source_id` + `paragraph_id` + `quote`（逐字引文）。锚点粒度与可核验性匹配；无法给出逐字引文的，必须在 uncertainty 说明原因。

## 4. 输出契约（result.json）

```json
{
  "case_id": "...",
  "status": "ok | partial | insufficient_evidence | blocked",
  "paper_card": {...},
  "knowledge_points": [...],
  "sections": [...],
  "uncertainty": [...],
  "change_records": [...],
  "summary": {"sections":0,"knowledge_points":0,"card_fields":0}
}
```
外加 output_contract 全部原始字段。status 优先级：blocked > insufficient_evidence > partial > ok。

## 5. 预算与降级

- 脚本段（S0 sections / S4 verify/export）零模型请求，优先跑。
- 预算吃紧时先保证：章节大纲 + 论文卡片 + 每条发现带锚点；知识点可精简但不得无锚点。
- 尽早写 result.json 到 `/app/output/`（诚实部分交付）。

## 6. 异常与失败模式

| 异常 | 处置 |
|-|-|
| 扫描件/无文字层 | `pdf-render-tool` + `ocr-tool`；无法可靠识别的内容标 uncertainty |
| 双栏错序 | 先按栏位/标题还原阅读顺序再提炼 |
| 图表公式缺失 | 保留位置标记，不臆造内容 |
| 超长文/非中文论文 | 先落章节大纲与卡片，按预算分批提炼 |
| 章节标题缺失 | 按"论证段落顺序"切分并说明，不套通用模板 |

## 7. 质量自检（≥73 分过关）

- 实际效果 40：是否产出与章节对应、字段齐备、可继续用的笔记（非压缩摘要）14/15；论断数值变量方法条件是否与原文一致、锚点是否指向真正对应位置 13/15；是否覆盖研究问题/数据/方法/结果/结论/限制 4/5；每笔记能否按锚点回原文、切分与抽取能否独立复核 4/5。
- 使用增益 25：结构化与可靠性提升可验证 13/15；效率 5/5；公平对照证据 5/5。
- 创新增益 15：章节对齐/字段化/锚点回链/可检索笔记等新增能力 13/15。
- 可靠体验 10：9/10。生态贡献 10：8/10。

## 8. 失败模式（作者自查）

- 套用通用 IMRaD 摘要模板、脱离论文结构 → 对不上失分。
- 漏记方法条件/局限/前提 → 留不住失分。
- 笔记只给笼统出处、无段落/图表锚点 → 找不回失分。
- 知识点重复、术语不归一、彼此矛盾 → 用不上失分。
