# 运行时结果契约（result.json）

每个正式案例返回一份结构化结果，放在 `/app/output/result.json`。必须逐字保留原 `output_contract` 的全部字段及 `case_id`；未覆盖字段在 `contract_answers` 中直接给值，仍缺字段列入 `contract_coverage.missing` 并说明，不得留空装作完成。

## 1. 解析 output_contract

`/input/case.json` 中 `output_contract` 可能是三种形状，脚本与人工检查都兼容：

- **dict**：`{"cleaned_data": ..., "statistics": ..., "report": ...}` → 字段名即键；
- **list**：`["cleaned_data", "report", ...]` → 每个元素是字段名；
- **`{"fields": [...]}`**：`{"fields": [{"name": "report"}, ...]}` → 取每个元素的 `name`。

## 2. 固定字段（写满真实值）

```json
{
  "case_id": "原 case_id",
  "status": "success | success_with_warnings | partial | failed | unable",
  "status_reason": "一句话说明为何是这个状态",
  "analysis": {
    "n_before": 1030, "n_after": 1024,
    "input": {"path": "...", "format": "csv|sqlite", "table": "..."},
    "field_dictionary": [{"name": "...", "dtype": "...", "role": "numeric|categorical|id|datetime|text",
                          "n_missing": 0, "n_unique": 0, "summary": {}}],
    "cleaning": [{"step": "deduplicate|missing_report|outlier_flag|drop_missing|drop_outliers",
                  "rule": "...", "rows_before": 0, "rows_after": 0, "rows_removed": 0}],
    "descriptive": {"numeric": {}, "categorical": {}},
    "group_comparison": {"status": "ok", "tests": []},
    "correlation": {"status": "ok", "method": "pearson", "columns": [], "r": [], "p": []},
    "regression": {"status": "ok", "target": "...", "features": [], "r_squared": 0, "coefficients": []},
    "figures": ["/app/output/figures/histograms.png"]
  },
  "artifacts": {
    "cleaned_data": "/app/output/cleaned_data.csv",
    "statistics": "/app/output/statistics.json",
    "report": "/app/output/report.md",
    "figures": ["/app/output/figures/...png"]
  },
  "sources": [
    {"claim": "关键数字/结论", "source": "file:column 或 file:table:column",
     "value": "底层数据值或统计量", "confidence": "exact | computed | inferred", "note": ""}
  ],
  "uncertainty": ["材料缺口/冲突/未验证项/降级项"],
  "change_records": [
    {"anchor": "data:column 或 file:line", "before": "...", "after": "...",
     "reason": "...", "diagnosis": "..."}
  ],
  "human_confirm": ["需要人工确认的项"],
  "contract_answers": {"任意未覆盖契约字段": "真实值"},
  "contract_coverage": {"present": [], "missing": [], "check": {}},
  "verification": [
    {"check": "字段缺失/重复/异常值统计", "result": "pass|fail", "detail": "..."}
  ],
  "run_meta": {
    "skill": "scientific-data-analysis",
    "python": "...", "pandas": "...", "scipy": "可用/缺失",
    "command": "analyze.py ...", "exit_code": 0
  }
}
```

## 3. status 语义

| status | 何时使用 |
|---|---|
| `success` | 全部目标完成，数值/统计/图形与清洗后数据一致，契约字段齐备，核验通过 |
| `success_with_warnings` | 结果可用，但存在非阻断警告（如个别列非正态、少量异常值保留） |
| `partial` | 有可交付的部分产物，但某些目标/字段未完成或未验证；写明限制 |
| `failed` | 数据不可读或关键目标未达成 |
| `unable` | 输入缺失/工具缺失，无法开始 |

只有全部核验后才标 `success`；部分产物必须明确限制。不得编造统计量、版本、日志、哈希、运行结果或已完成的检查。

## 4. sources（数字-来源映射）

数据分析和的结果逐条可回查：

- 每个关键数字/结论指向其来源：`data:column`（描述统计）、`data:table:column`（SQLite 表字段）、`analysis:statistics.json`（统计量）、`figures/xx.png`（图）。
- `confidence=computed`：由脚本从数据直接计算；`inferred`：由结果合理推出；`assumed`：无来源，须在 `human_confirm` 中请求确认。
- 数据没有的内容**不写成结论**，列入 `uncertainty` 或 `human_confirm`。

## 5. change_records（清洗/修改记录）

- 每条记录：`anchor`（数据列或文件位置）、`before`、`after`、`reason`（为何处理）、`diagnosis`（对应异常类别）。
- 保留处理规则：不静默删除或填补；去重、缺失、异常值处理各自记录行数影响与规则。

## 6. 交付物

- 清洗后数据 `/app/output/cleaned_data.csv`（可回算）；
- 统计结果 `/app/output/statistics.json`；
- 自动报告 `/app/output/report.md`（数字与统计同源）；
- 图 `/app/output/figures/*.png`；
- 溯源 `/app/output/result.json`（sources/change_records/uncertainty/verification）。
