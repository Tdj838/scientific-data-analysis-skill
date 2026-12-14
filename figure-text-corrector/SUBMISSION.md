# figure-text-corrector Skill — 提交说明

## 好任务：解决什么真实问题，为什么值得做

科研图片的文字标签是整张图的「信息接口」，但恰恰最容易出错：拼写错误（如 `MAPs`/`MMPs` 混写）、
科学符号遗漏或错用（上下标、希腊字母）、单位写法不规范（`ml`/`mL`、`um`/`μm`）。当需要把短标签换成
长标签，或按期刊要求做中英双语版本时，又叠加了排版问题：文字拥挤、重叠、遮挡数据点或结构，字号失衡。
这些问题如果交给「只生成一张好看的图」的通用模型，结果常常是文字仍然错、或为了排版擅自改词删限定语，
甚至把图形结构一起改掉。

本作品把「文字修正与中英双语排版」做成一个可复用 Skill：读入原图与给定正确文字/对照表，逐条**定点**
替换目标标签（只改文字，不动图形），按字体要求做换行/字号/位置避让，再**逐条视觉复核**并落盘核对结果，
让改后的文字准确、语言版本正确、排版清楚，同时保留原有图形与逻辑关系。

## 好作品：方案怎么用、关键流程、输入输出与适用条件

**入口**：`SKILL.md`（含 `name`/`description` YAML frontmatter）。规则拆到 `references/`
（`text-correction.md` 文字与符号核对、`bilingual-typeset.md` 中英排版、`result-contract.md` 契约），
脚本拆到 `scripts/`（`run_all.py` 编排、`check_result_contract.py` 契约检查、`draw_text.py` 确定性文字绘制）。

**输入**（以 `/input` 为准）：`case.json`（`case_id`、`output_contract`）、`task.md`（修正要求与**准确替换文字**）、
`font_rules.json`（字体/字号/颜色）、`capability_scope.json`（允许/禁止范围）、`terms.json`（中英对照表，提供时）、
`original.png`（原图，视觉读取）。

**输出**（`/app/output/`）：修正后的 `figure.png`；逐条核对结果 `labels_check.json`；满足 `output_contract` 的
`result.json`（`case_id` + `figure` + `labels_check`）。

**关键流程**（3 条命令 + 模型视觉替换）：

1. `run_all.py start` 扫描输入、解析任务/字体/范围/对照表，写 `brief` 与 `result.json` 骨架（status=partial）；
2. 模型视觉读 `original.png`，从 task.md/terms.json 建修正清单，逐条**定点替换**：优先「擦除旧文字 + `draw_text.py`
   确定性绘制准确文字」，备选「生图模型定点替换（提示词原文粘贴 expected）」，并按 `bilingual-typeset.md` 排版避让；
3. 视觉逐条复核后写 `labels_check.json`，`run_all.py finalize` 跑契约检查。

**适用条件**：科研图（流程/通路/示意图）内文字标签的拼写/符号/单位修正，以及按给定对照表做的中英/双语排版。
**不适用**：真实实验数据统计图的数值计算；没有图片输入的纯写作/翻译；需要自行决定术语翻译的任务（术语一律以
task.md/terms.json 为准，不自行翻译、不删科学限定语）。

## 好效果：实际验证过什么、结果如何、还有哪些限制

以下为本作品**实际做过的验证**（自备合成案例，非平台正式评分）：

- **合成案例**：用 PIL 生成一张含两个蓝色框与连线的原图，左侧标签 `MAPs`（错字）、右侧 `10 ml`（单位错误），
  配 `task.md`（给定正确写法）、`font_rules.json`、`capability_scope.json`（只允许文字编辑）与 `case.json`
  （`output_contract` 为 `figure` + `labels_check`）。
- **扫描与骨架**：`run_all.py start` 正确识别 case_id、原图、字体规则，产出 partial 骨架。
- **确定性修正**：`draw_text.py` 擦除旧文字并绘制 `MMPs` 与 `10 mL`；视觉复核输出 `figure.png` 确认两处文字
  已改对、两个框与连线保留未变。
- **契约检查**：`check_result_contract.py` 对 `figure`/`labels_check` 两字段判定 pass（2/2，文件齐备）。
- **已知限制（诚实说明）**：① 本次验证在本地按 SKILL.md 步骤执行，**未**经过平台 DeepSeek Harness 的真实运行
  与评分；对未见过案例的泛化以平台实际评分为准。② `draw_text.py` 的确定性文字绘制需要可用的字体：拉丁文本
  有内置回退；中文文本需要环境提供 CJK TrueType 字体（脚本列出常见 Linux 路径并如实报告跳过项）。③ 原图若
  为复杂背景（非纯色），擦除旧文字需要生图模型 inpaint 配合，`draw_text.py` 的纯色背景擦除会受限，此时走
  生图模型路径并在 `uncertainty` 说明。
