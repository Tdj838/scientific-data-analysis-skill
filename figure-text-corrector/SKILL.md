---
name: figure-text-corrector
description: >-
  科研图片文字标签的定点修正与中英双语排版。读取 /input 中的原图（original.png）、任务说明
  （含准确的替换文字）、字体要求（font_rules.json）、能力范围（capability_scope.json）与中英
  对照表（terms.json，提供时），逐条核对并修正拼写、数字、单位与科学符号，按要求的语言版本
  （中文/英文/双语）重排文字（换行、字号、位置避让，不遮挡图形），保留非目标图形与逻辑关系，
  输出修正后的 figure.png、标签核对结果 labels_check.json 与满足 output_contract 的 result.json。
  触发：科研图文字修正、标签纠错、错别字、单位规范、中英双语排版、图内文字替换、科学符号修正。
  不触发：真实实验数据统计图的数值计算、没有图片输入的纯写作/翻译、需要自行创造术语翻译的任务。
---

# 科研图片文字修正与中英双语排版

把「一张原图 + 修正要求 + 准确文字/对照表 + 字体要求」推进为**文字准确、语言版本正确、排版清楚、
非目标内容不变**的修正图：读输入 → 建修正清单 → 逐条定点替换 → 排版避让 → 逐条核对 → 写结果。
先完整阅读本文件；正式案例再按需读 `references/` 下的 `text-correction.md`、`bilingual-typeset.md`、
`result-contract.md`。

## 目标与总原则（先读，再动手）

1. **逐条读输入。** 读 `/input/case.json`（`case_id`、`output_contract`）、`task.md`（修正要求与
   **准确的替换文字**）、`font_rules.json`（字体/字号/颜色）、`capability_scope.json`（允许/禁止改动的范围）、
   `terms.json`（中英对照表，提供时）。`original.png` 用视觉能力逐标签看清内容与位置。实际文件是唯一事实依据。
2. **文字零臆造。** 替换文字**逐字符照抄** task.md / terms.json 给的正确写法，不自己拼写、不自己翻译、
   不缩写、不删科学限定语；科学符号（上下标、希腊字母、单位、公式）按给定写法，不擅自改写。
3. **语言版本严格。** 输出语言版本（中文/英文/双语）严格按 case 要求；不做未要求的版本；不因 task.md
   用中文提问就把「要求保持英文」的图改成中文，反之亦然。
4. **排版清楚。** 长标签换行、字号与位置避让，不得重叠、拥挤或遮挡关键图形；字体/字号/颜色按 font_rules.json。
5. **非目标零改动。** 只改目标文字标签；图形结构、颜色、连线、箭头、图标、坐标位置一律不变。
6. **诚实核对。** 修正后视觉复核每条标签，写 `labels_check.json`；不确定/看不清的标 `unverified` 并写原因。

## 快速流程（900 秒预算内的最小可交付路径）

> `SKILL_DIR` 为本技能目录（平台通常为 `/skills/weekly-skill`）。命令用绝对路径。第一步先落盘 partial。

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start \
    --case /input/case.json --task /input/task.md --root /input \
    --work /app/work --out /app/output
```

`start` 做机械事并写出 `result.json` 骨架（status=partial）与 `work/brief.md`（case_id、output_contract、
任务文本、字体要求、能力范围、terms 摘要、原图信息）。

随后按顺序（模型请求主要用于「读图、定修正清单、定点替换、视觉复核」，脚本做机械步骤）：

| 步 | 动作 | 产出 |
|---|---|---|
| 2 | 视觉读 `original.png`，定位每条目标标签与相邻图形 | 理解 |
| 3 | 从 task.md/terms.json 建修正清单（旧→新、位置、语言、字体） | `work/corrections.json` |
| 4 | 逐条定点替换文字（见下），排版避让 | 修正后图 |
| 5 | 写 `figure.png` | `output/figure.png` |
| 6 | 视觉复核每条标签，写核对结果 | `output/labels_check.json` |
| 7 | 回填契约字段 + finalize | `output/result.json` |

**时间不够时的降级顺序**：先保证「每条目标标签的文字改对、语言版本对」（覆盖"文字准确、语言对"），
再保证「排版不遮挡」（覆盖"清楚易读"），最后补 labels_check 的逐条说明与契约回填（覆盖"可复核"）。

## 输入识别与边界

1. **原图是 PNG 位图**（`original.png`）：用视觉能力读取，定位每个文字标签的**大致位置**、字号、颜色与
   相邻图形；看不清的细节标 `unverified`，不臆造。
2. **task.md** 给出「哪些标签要改、改成什么」的**准确文字**；这是替换的唯一来源。若 task.md 与 terms.json
   冲突，以 task.md 的**目标输出语言版本**为准、术语以 terms.json 为准，冲突写 `uncertainty`。
3. **font_rules.json** 给出字体/字号/颜色/是否双语等排版要求；字段名不固定，按内容语义读取，读不到就
   沿用原图字号/颜色并在 `uncertainty` 说明。
4. **capability_scope.json** 给出允许/禁止改动的范围；只在其允许范围内修改，越界一律不做并记录。
5. **terms.json**（提供时）是中英对照的唯一来源：目标中文用 `zh` 列，英文用 `en` 列，**不自行翻译**。

## 修正清单（corrections）

从 task.md 提取，写成 `work/corrections.json`，每条含：

```json
{ "id": "c1", "target": "原标签文字", "location": "第几张图/哪个位置（框/箭头/坐标轴等）",
  "expected": "准确替换文字（逐字符）", "language": "zh|en|bilingual",
  "font": {"family": "...", "size_pt": 0, "color": "#..."}, "wrap": "是否换行/几行",
  "forbidden_change": "该标签之外不得改动的内容" }
```

规则：`expected` 必须与 task.md/terms.json **完全一致**（含大小写、空格、上下标标记、单位）；数量与
task.md 列出的修正条数一致，不遗漏、不额外加改。

## 逐条定点替换

对每条修正，只改目标标签，其余保持原样：

1. **定位**：在原图找到目标标签及其所在图形（框/箭头/坐标轴），记录其位置与背景。
2. **替换**：按可用工具二选一，优先保证文字准确：
   - **首选（确定性文字）**：先用生图模型/擦除工具把旧文字抹平（还原背景），再用脚本
     `draw_text.py` 按 font_rules 在相同位置绘制 `expected` 的准确文字（PIL 直接渲染字符，逐字符可控）；
   - **备选（生图模型定点替换）**：给生图模型精确指令——「仅把图中『旧文字』替换为『新文字（逐字符）』，
     保持字号/颜色/字体/背景与其余图形完全不变」，提示词必须**原文粘贴 expected**，不得转述。
3. **排版避让**：若 `expected` 明显长于原文（或要求双语），按 `references/bilingual-typeset.md` 换行/调字号/
   移位，**不得遮挡关键图形**；必要时微调该标签位置并记录在 change_records，不改其他元素。
4. **连续两次替换失败或文字仍错**：停止重试同一策略，改用另一策略或标 `unverified` 并写原因。

## 语言版本（严格）

- 输出只做 case 要求的语言版本；要求中文就全改中文，要求英文就保持/改英文，要求双语就同时给两种。
- **不因 task.md 用中文提问就擅自把英文图改中文**；**不自行翻译术语**（用 terms.json）；**不为了排版
  缩短而删掉科学限定语**（R04 等明确要求删除的除外，按 task.md 执行并记录）。

## 结果（labels_check.json + result.json）

按 `references/result-contract.md` 维护：

- `output/figure.png`：修正后的完整图片（含全部改动，非局部截图）。
- `output/labels_check.json`：逐条核对结果——每条含 `id/target/expected/actual/status(ok|mismatch|unverified)/
  note`，`summary` 汇总 total/ok/mismatch/unverified。
- `output/result.json`：`case_id` + `figure` + `labels_check`（回填 output_contract 全部字段）+ `status` +
  `verification` + `uncertainty` + `change_records` + `run_meta`。

## 验证与最终交付

1. **文字核验**：视觉逐条对比 `expected` 与输出图中的实际文字（含符号/单位/上下标/语言版本）。
2. **排版核验**：检查无重叠/拥挤/遮挡关键图形。
3. **契约检查**：运行 `check_result_contract.py` 确认 `figure`、`labels_check` 两个字段与文件齐备。
4. 全部核对通过才标 `success`；部分未核/未改标 `partial` 或 `success_with_warnings`；不编造已完成的检查。

## 异常处理（Failure modes）

| 症状 | 动作 |
|---|---|
| original.png 读不到/看不清某标签 | 标 `unverified`，写清看不清什么，不臆造 |
| task.md 未给准确替换文字 | 不自行翻译/拼写，写 `human_confirm`，该条 `status=unverified` |
| 字体在环境中缺失 | 用最接近的可用字体，`uncertainty` 说明；中文缺字用 PIL 中文字体或生图模型 |
| 生图模型把文字写错 | 改用 draw_text.py 确定性绘制；仍失败标 `mismatch/unverified` |
| 长标签无处避让 | 按规则降字号/换行；仍遮挡则写 `uncertainty` 并选「最小遮挡」方案 |
| capability_scope 禁止某改动 | 不做，记录「越界未做」 |
| 时间/预算不足 | 保留已落盘 partial，写清卡点 |

连续两次同一策略失败后停止重复，改读原始文件或请求人工方向。

## 预算与节奏（900 秒 / 64 次模型请求 / 单次 ≤16384 tokens）

- 1 次读契约与任务，1 次视觉读原图，1 次建修正清单，每条修正 1–2 次替换 + 1 次复核，1 次 finalize；
- 生图/绘制用于「替换文字」，视觉用于「读图与复核」，脚本用于「扫描/骨架/契约检查」；
- 先落盘 partial，再增量完善；不在 900 秒内反复重绘已正确的部分。
