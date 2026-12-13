# scientific-data-analysis Skill

把一份原始表格（CSV/TSV 或 SQLite 表）加一句需求，推进到可交回、可复核、可重跑的分析报告：数据导入与字段对齐 → 清洗（缺失/重复/异常，记录规则与行数影响）→ 描述统计与推断统计（含前提校验、多重比较校正、效应量）→ 可视化 → 报告数字回填。输出清洗后数据、统计 JSON、图 PNG、可回算的报告与 `result.json`（含 sources/change_records/uncertainty/verification）。

## 目录

```
SKILL.md                    技能主文档（工作流、验证、异常处理、预算）
README.md                   本文件
scripts/analyze.py          核心分析流水线（确定性、防御式）
scripts/run_all.py          编排：start / analyze / finalize
scripts/check_result_contract.py  result.json 与 output_contract 的核对
references/result-contract.md    result.json 字段与状态语义
references/cleaning-rules.md     缺失/重复/异常值处理规则
references/stats-methods.md      统计方法选择与前提校验
references/analysis-checklist.md 交付前核对清单
assets/demo/demo.csv        合成示例数据（明确标注为虚构）
```

## 依赖与版本

- Python 3.10+，`numpy`、`pandas`、`matplotlib` 必需；`scipy` 强烈建议（缺 scipy 时脚本退化到 numpy-only，检验无 p 值，并在 run_meta 声明）。
- 评测环境通常预装 scientific-python 与 SQLite。安装：`pip install numpy pandas matplotlib scipy`。

## 快速使用

```bash
SKILL_DIR=/skills/weekly-skill
# 1) 落盘骨架
python3 "$SKILL_DIR/scripts/run_all.py" start \
    --case /input/case.json --task /input/task.md \
    --root /input --work /app/work --out /app/output
# 2) 读 /app/work/brief.md 确定数据文件与任务意图
# 3) 跑分析（组间比较示例；回归加 --target <列>；删除类操作只在任务要求时加）
python3 "$SKILL_DIR/scripts/run_all.py" analyze \
    --root /input --work /app/work --out /app/output --group species
# 4) 读 output/report.md 与 output/statistics.json，回填 result.json 契约字段
# 5) 契约检查
python3 "$SKILL_DIR/scripts/check_result_contract.py" \
    --case /input/case.json --result /app/output/result.json --check-files
```

## 方法要点

- **组间比较**：Shapiro-Wilk 正态性 + Levene 方差齐性 → 满足则 ANOVA（η²，两两 Welch t + Holm），否则 Kruskal-Wallis（ε²，两两 Mann-Whitney U + Holm）。
- **相关**：Pearson（线性）或 Spearman（单调/非正态）。
- **回归**：OLS，报告系数/标准误/t/p、R²、调整 R²、F。
- **清洗**：精确去重；缺失默认报告不填补；异常值默认 IQR 1.5×标记保留——删除/填补只在任务明确要求时进行，且记录规则与行数。

## 适用边界

- 适用：结构化表格数据（CSV/TSV/SQLite）的描述统计、组间比较、相关、回归、可视化与报告生成。
- 不适用：无表格数据的纯写作/翻译；需要领域先验的因果推断与外部泛化（此类结论只写为限制）；未经任务授权的数据删除或填补。

## 失败与自查

脚本返回码 0/2/3/4 分别表示完成/部分完成/输入问题/缺依赖；部分完成时先读 `output/analysis_result.json` 与 `result_error.txt`。契约核对看 `check_result_contract.py` 的 `missing` 与 `file_issues`。详见 SKILL.md 的"异常处理"表与 references/analysis-checklist.md。
