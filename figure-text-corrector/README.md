# figure-text-corrector

一个可复用的 Agent Skill：修正科研图片中的文字标签（拼写、数字、单位、科学符号），并按给定对照表完成
中英/双语排版，输出 `figure.png`、逐条核对结果 `labels_check.json` 与满足 `output_contract` 的 `result.json`。

## 它解决什么问题

- 文字/数字/单位/符号错误（`MAPs`→`MMPs`、`ml`→`mL`、上下标、希腊字母）；
- 语言版本不符（中文/英文/双语严格按要求，不擅自翻译、不因 prompt 语言而改语言）；
- 长标签/双语导致的拥挤、重叠、遮挡图形；
- 修正时误改非目标图形与逻辑关系。

## 核心机制

- **文字零臆造**：替换文字逐字符照抄 `task.md`/`terms.json`，不自己翻译、不删科学限定语；
- **定点替换**：只改目标标签，图形结构/颜色/连线/位置不变；
- **确定性文字优先**：擦除旧文字后用 `draw_text.py`（PIL）绘制准确文字，生图模型作备选并原文粘贴文字；
- **逐条视觉复核**：`labels_check.json` 记录 expected/actual/status，诚实标注 `unverified`。

## 目录

```
SKILL.md                        入口（name/description frontmatter）
SUBMISSION.md                   提交说明（好任务/好作品/好效果）
references/text-correction.md   文字、数字、单位与科学符号核对规则
references/bilingual-typeset.md 中英双语排版（换行/字号/避让/字体）
references/result-contract.md   result.json 与 labels_check.json 契约
scripts/run_all.py              start / finalize 编排
scripts/check_result_contract.py 契约字段与文件检查
scripts/draw_text.py            PIL 确定性文字绘制（含字体回退）
```

## 调用方式（平台挂载后）

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start \
    --case /input/case.json --task /input/task.md --root /input \
    --work /app/work --out /app/output
# …模型视觉读原图、建修正清单、逐条定点替换、逐条复核…
python3 "$SKILL_DIR/scripts/run_all.py" finalize \
    --case /input/case.json --task /input/task.md --root /input \
    --work /app/work --out /app/output
```

## 输入/输出

- 输入：`/input/case.json`、`task.md`、`font_rules.json`、`capability_scope.json`、`terms.json`（提供时）、`original.png`。
- 输出：`/app/output/figure.png`、`/app/output/labels_check.json`、`/app/output/result.json`。

## 适用与限制

适用：科研图内文字标签的拼写/符号/单位修正，以及按给定对照表的中英/双语排版。
不适用：真实实验数据统计图的数值计算；无图片输入的纯写作/翻译；需自行决定术语翻译的任务。
