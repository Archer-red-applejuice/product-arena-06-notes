# 文献结构化笔记 — Schema 与核验口径

## 数据流

```
/input/case.json + PDF/文本材料
        │  (S0) Agent 抽取段落 + notes.py sections
        ▼
/app/work/pdf_blocks.json + sections.json   # 段落 + 论文自身章节大纲
        │  (S1/S2/S3) Agent 逐节提炼
        ▼
/app/work/notes.json                        # {case_id, sections, paper_card, knowledge_points, uncertainty, change_records}
        │  (S4) notes.py verify
        ▼
/app/work/verification_report.json          # 卡片完整/锚点有效/知识点冲突 核验清单
        │  (S4) notes.py export
        ▼
/app/output/{result.json, paper_card.json, knowledge_points.csv, notes.md, index.md}
```

## paper_card 字段

research_question / objective / methods(含条件) / data / key_findings(每条带 anchor) / limitations / contributions / conditions(结论成立前提)

## knowledge_point 字段

kp_id / concept(归一化) / type(definition|method|result|limitation|condition) / statement(蒸馏论断) / anchor{source_id,paragraph_id,quote 逐字} / uncertainty / related[]

## 核验检查项（notes.py verify）

| 检查 | 级别 | 说明 |
|-|-|-|
| card_field | FAIL | paper_card 八个字段缺失 |
| sections | WARN | 未记录章节大纲（笔记可能脱离论文结构） |
| kp_duplicate | FAIL | kp_id 重复 |
| anchor | FAIL | 缺 source_id/paragraph_id 或缺 quote/statement |
| anchor（同文） | WARN | statement 与 quote 完全相同（未蒸馏） |
| uncertainty | WARN | 未记录不确定度 |
| kp_review | CONFIRM | 同一 concept 多条，需确认无冲突/重复 |

FAIL 必须修复；WARN 尽量修复；CONFIRM 人工确认。

## 四不变式 ↔ 机制对照

| 不变式 | 机制 |
|-|-|
| 对得上 | notes.py sections 从论文自身标题推导大纲，保留原顺序 |
| 留得住 | paper_card 八字段，含 conditions 前提 |
| 找得回 | 每条知识点 anchor{source_id,paragraph_id,quote}，verify 校验 |
| 用得上 | knowledge_points.csv 可检索 + paper_card.json 可比较 + index.md 索引 |

## 评分对照（100 + GitHub 5）

实际效果40 / 使用增益25 / 创新增益15 / 可靠体验10 / 生态贡献10 / GitHub5。

## 失败模式

- 套通用 IMRaD 模板脱离结构 → 对不上失分。
- 漏记方法条件/局限/前提 → 留不住失分。
- 笼统出处无段落锚点 → 找不回失分。
- 术语不归一、知识点重复矛盾 → 用不上失分。
