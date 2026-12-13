---
name: scientific-data-analysis
description: >-
  围绕“科研多步骤数据分析”完成从原始表格/SQLite 到可复核报告的全链路：数据导入与字段对齐、
  缺失值/重复/异常值清洗（记录规则与行数影响）、描述统计与推断统计（含正态性/方差齐性/独立性前提校验、
  多重比较校正、效应量）、回归与相关、图型选择与生成、报告数字回填与版本溯源。输出清洗后数据、
  统计结果、图、可回算的报告与 result.json（含 sources/change_records/uncertainty/verification）。
  触发：数据分析、数据清洗、统计检验、组间比较、方差分析、回归、相关、可视化、绘图、报告、
  缺失值处理、异常值检测、去重、SQLite/CSV 表格分析、data analysis、data cleaning、statistics、
  hypothesis testing、visualization、report。不触发：无表格数据输入的纯写作/翻译/图片生成任务。
---

# 科研多步骤数据分析

把一批原始表格加一句需求，推进到**可交回、可复核、可重跑**的分析报告：导入 → 字段核对 → 清洗 →
统计 → 出图 → 报告，每一步记录输入、规则、结果与失败状态，汇总数字能回到数据行与计算步骤。先完整
阅读本文件，正式案例再读 `references/result-contract.md`、`references/cleaning-rules.md`、
`references/stats-methods.md` 与 `references/analysis-checklist.md`。

## 目标与调度（先读，再动手）

交付真实算出来的结果，而不是"正确的图样式 + 错误的数字"。核心纪律：

1. **逐条读输入与输出契约。** 读 `/input/case.json`、`task.md`（通常为 `/input/task.md`，以运行环境为准）、
   `environment/resources.yaml`（提供时）以及实际数据文件/数据库。提取 `case_id`、`output_contract`、
   目标任务（清洗/统计/可视化/回归/分类/查询）与禁止改动项。实际文件是唯一事实依据，不依据错误的领域标签补造数据。
2. **尽早落盘。** 原输入只读；在 `/app/work` 建副本，最终产物放 `/app/output`。第一步用 `run_all.py start`
   写诚实的 result.json 骨架（status=partial），之后每形成可用产物就更新。900 秒内优先保证数据、统计、图、日志与状态真实落盘。
3. **识别任务类型。** 区分纯描述统计、组间差异、回归/预测、相关、分类/聚类、多表/数据库查询。只做任务授权范围；
   方法按数据结构选择并写明依据。
4. **保留计算依据。** 清洗记录规则与行数影响；每个统计量保留前提校验与效应量；报告数字与统计文件同源。
5. **诚实标注异常。** 缺失、异常值、查询失败、无法解释的结果分别说明，不静默修改或掩盖。

## 快速流程（900 秒预算内的最小可交付路径）

> `SKILL_DIR` 为本技能目录（平台通常为 `/skills/weekly-skill`）。命令用绝对路径，不依赖当前工作目录。
> **第一步先落盘，保证任何时候都有一份可提交的部分结果。**

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start \
    --case /input/case.json --task /input/task.md \
    --root /input --work /app/work --out /app/output
```

`start` 做机械事并立即写出 `result.json`（status=partial）：

1. 扫描 `/input`，按角色分类（config/data/database/other），写 `work/sources.json`；
2. 定位数据文件（CSV/TSV 或 SQLite），写 `work/brief.md`（任务摘要、契约字段、数据清单）；
3. 生成 `output/result.json` 骨架。

随后按顺序读写：

| 步 | 动作 | 命令/位置 |
|---|---|---|
| 2 | 读 `work/brief.md` 与 `work/sources.json`，确认数据文件、格式、表名与契约字段 | 直接读文件 |
| 3 | 读 `task.md` 确定任务意图，指定 `--group`（组间比较的分类列）或 `--target`（回归目标列） | 见"统计口径" |
| 4 | 运行分析流水线：`run_all.py analyze --group ... --target ...` | 见下 |
| 5 | 读 `output/report.md` 与 `output/statistics.json`，按任务要求核对结论并**回填契约字段**：把每个 `output_contract` 字段的值写入 result.json 顶层或 `contract_answers`（例：`report` 字段写报告全文，`statistics` 字段写统计 JSON 文本，`cleaned_data` 写清洗后数据路径或摘要） | 直接读文件后编辑 result.json |
| 6 | 按 `references/analysis-checklist.md` 逐项核对；`run_all.py finalize` 跑契约检查 | 见"验证与交付" |

**时间不够时的降级顺序**：先保证 `cleaned_data.csv + statistics.json + report.md` 覆盖任务核心数字（覆盖"算得对"），
再补图（覆盖"看得见"），最后补 sources/change_records 逐条溯源与契约回填（覆盖"可复核"）。任何情况都不要留空字段而不说明。

## 输入识别与边界

1. **材料**：`case.json` 里数据字段名不固定（`data`/`dataset`/`file`/`path`/`sqlite`/`table`/`materials`/`files`…），
   `run_all.py` 不依赖字段名，直接遍历 `/input` 找 CSV/TSV/TXT 或 SQLite。找不到任何数据则 `status=unable` 并说明缺什么（不猜内容）。
2. **输出契约**：`output_contract` 可能是 dict、list 或 `{"fields": [...]}`，脚本三种都解析。契约字段先按别名表回填，
   未覆盖字段在 `result.json` 的 `contract_answers` 里直接给值；仍缺字段列入 `contract_coverage.missing`，不得留空装作完成。
3. **材料与标签冲突**：以实际文件内容为准，并在 `run_meta`/`uncertainty` 记录"标签与内容不一致"。
4. **数据边界**：不适用/无把握的推断（因果、外推、小样本泛化）写成限制，不写成结论。

## 输出契约（result.json）

按 `references/result-contract.md` 维护 `/app/output/result.json`，逐字保留原 `output_contract` 的全部字段及 `case_id`。核心字段：

- `status`：`success` / `success_with_warnings` / `partial` / `failed` / `unable`，由校验决定，不由乐观决定；
- `analysis`：字段字典、清洗记录、描述统计、统计检验、相关/回归、图；
- `artifacts`：清洗后数据、统计 JSON、报告 MD、图 PNG 的路径；
- `sources`：每个关键数字/结论定位到 `data:column`、`data:table:column`、`analysis:statistics.json` 或图文件；
- `uncertainty`：缺失、异常、冲突、未验证、降级项；
- `change_records`：清洗/修改前后、规则、行数影响、依据；
- `human_confirm`：需人工确认的项；
- `verification`：实际执行的检查逐条 pass/fail；
- `contract_coverage` / `run_meta`：契约覆盖与工具链、版本、命令。

## 工程与工具链

用脚本做机械而可复算的步骤，判断留给任务解释与人工核对：

```bash
python3 /skills/weekly-skill/scripts/run_all.py analyze \
    --root /input --work /app/work --out /app/output \
    [--table NAME] [--group COL] [--target COL] [--drop-missing] [--drop-outliers]
```

`analyze.py` 直接可用（见 `scripts/analyze.py`）：

```bash
python3 /skills/weekly-skill/scripts/analyze.py --db /input/data.sqlite --table iris \
    --group species --out /app/output
python3 /skills/weekly-skill/scripts/analyze.py --data /input/concrete.csv \
    --target strength --out /app/output
```

参数约定：`--data`/`--db` 指定数据文件；`--table` 指定 SQLite 表（缺省取第一个表）；`--group` 指定组间比较的分类列；
`--target` 指定回归目标列；`--drop-missing`/`--drop-outliers` 仅在任务明确要求删除时使用；`--corr pearson|spearman`
选相关系数。脚本返回码：0 完成；2 部分完成（读 analysis_result.json）；3 输入问题；4 缺依赖。

脚本职责与边界：

- **字段字典**：自动推断角色（numeric/categorical/id/datetime/text），报告缺失数与唯一值数。
- **清洗**：精确去重（全列相同，保留首条）；缺失默认**报告不填补**；异常值默认 **IQR 1.5 倍标记保留**；每步记录规则与行数影响。
- **统计**：组间比较自动做 Shapiro-Wilk 正态性 + Levene 方差齐性，据此选 ANOVA（+η²，两两 Welch t + Holm）或
  Kruskal-Wallis（+ε²，两两 Mann-Whitney U + Holm）；相关（Pearson/Spearman）带 p 值；回归（OLS）给系数/标准误/t/p/R²/调整 R²/F。
- **出图**：直方图、按组箱线图、相关热图、目标-特征散点图，存 PNG。

脚本不能替代科学判断：必须读 `report.md` 与 `statistics.json` 核对数字是否回答任务问题；方法选择依据写进结果的 `method_reason`。

## 统计口径与图型选择

按 `references/stats-methods.md` 执行，关键规则：

- **组间差异**：先校验正态性（Shapiro-Wilk）与方差齐性（Levene）再选 ANOVA/Kruskal-Wallis；多重比较一律报告校正后 p 值；报告效应量。
- **相关**：Pearson 用于线性近似正态，Spearman 用于单调/非正态；"相关"不是"因果"。
- **回归**：报告 R²/调整 R² 与每个系数的不确定性（标准误/p）；残差前提不满足时说明，不静默假设成立。
- **图型匹配意图**：分布→直方图；组间比较→箱线图；变量关系→相关热图/散点；坐标轴、分组、聚合层级与底层数据一致，
  不用缩放或轴截断掩盖差异。
- 每个数字都能在 `statistics.json` 与 `cleaned_data.csv` 里回算；四舍五入不掩盖关键差异。

## 验证与最终交付

1. **数字核验。** 对照任务逐项检查：字段字典覆盖所有列；清洗前后行数一致；统计方法符合前提；报告数字与 `statistics.json` 一致。
2. **图核验。** 图已真实生成（PNG 存在且非空），图型与结论意图一致；未查看不能写"视觉检查通过"。
3. **溯源核验。** 每个关键数字在 `sources` 有来源；每步清洗在 `change_records` 有规则与行数；异常在 `uncertainty` 说明。
4. **契约检查。** 更新 result.json 后运行：

```bash
python3 /skills/weekly-skill/scripts/check_result_contract.py \
    --case /input/case.json --result /app/output/result.json --check-files
```

该检查不替代科学核验。若脚本不识别某种嵌套契约，按实际契约人工补充检查，并在结果记录覆盖范围。

最终状态只有所有目标、数字与图均验证后才标 `success`；部分产物必须明确限制。不得编造统计量、版本、日志、哈希、运行结果或已完成的检查。

## 异常处理（Failure modes）

| 症状 | 动作 |
|---|---|
| 数据文件找不到 | `status=unable`，写明缺什么；不要猜路径或补造数据 |
| CSV 编码/分隔符无法解析 | 脚本自动尝试 UTF-8/Latin-1/CP1252 与 `,`/`\t`/`;`；仍失败则 `status=failed` 并保留原始文件 |
| SQLite 表名未知 | 用脚本列全部表名（默认取第一个），或按任务指定 `--table`；无表则 `failed` |
| 列缺失 / 类型不符 | 字段字典如实记录；目标列不存在时 `--group`/`--target` 忽略并在结果说明，不静默改名 |
| 空表 / 全缺失 | `status=failed`（或 `partial` 若部分列可用），写明哪些列不可用 |
| 正态性/方差齐性不满足 | 改用非参数方法（脚本自动），在 `method_reason` 与 `uncertainty` 说明 |
| 样本量过小 | 写明检验前提与功效限制；不宣称不成立的结论 |
| 除零/空组/单一组 | 捕获并记录；该检验标 `not_run` 并说明原因 |
| 缺 pandas/scipy 依赖 | `analyze.py` 缺 scipy 时退化到 numpy-only（无 p 值），在 run_meta 声明；缺 pandas 则 `failed` 说明缺依赖 |
| 时间/预算不足 | 保留已落盘的 partial 产物，写清卡点与下一步 |

连续两次同一策略失败后停止重复，改读原始日志/数据或请求人工方向。

## 最小示意调用

`assets/demo/` 是合成输入：一个含分组、缺失值、重复行与离群点的 `demo.csv`（明确标注为虚构），不是正式案例答案。

```bash
python3 /skills/weekly-skill/scripts/analyze.py \
    --data /skills/weekly-skill/assets/demo/demo.csv \
    --group group --out /tmp/demo-out
```

示意输出须标明为示例，不得冒充正式案例结果。

## 预算与节奏（900 秒 / 64 次模型请求）

- 1 次请求读契约，1 次 `start`，1 次 `analyze`，1 次读统计并回填，1 次 `finalize`；其余留给核对与修复。
- 脚本一次性产出绝大部分数字与图，模型请求主要用于读任务、选 `--group`/`--target`、核对结论与回填契约字段。
- 先落盘 partial，再增量完善；不要在 900 秒内追求额外装饰。
