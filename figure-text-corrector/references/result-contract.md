# 运行时结果契约（result.json 与 labels_check.json）

每个案例返回结构化结果 `/app/output/result.json`，必须保留原 `output_contract` 的全部字段及 `case_id`。

## 1. 本挑战的 output_contract（已确认形态）

```json
{
  "figure":       {"type": "path", "required": true, "value": "figure.png"},
  "labels_check": {"type": "path", "required": true, "value": "labels_check.json"}
}
```

即：result.json 顶层要有 `figure` 与 `labels_check` 两个字段，值指向实际产出的文件（相对 `output_root`）。

## 2. result.json 固定字段（写满真实值）

```json
{
  "case_id": "G04-R01",
  "figure": "figure.png",
  "labels_check": "labels_check.json",
  "status": "success | success_with_warnings | partial | failed | unable",
  "status_reason": "一句话说明为何是这个状态",
  "artifacts": {
    "figure": "/app/output/figure.png",
    "labels_check": "/app/output/labels_check.json"
  },
  "corrections": [
    {"id": "c1", "target": "原标签", "expected": "正确文字", "language": "zh|en|bilingual",
     "status": "ok | mismatch | unverified"}
  ],
  "change_records": [
    {"anchor": "label:<id>", "before": "...", "after": "...", "reason": "按 task.md 修正/翻译/删除"}
  ],
  "uncertainty": ["看不清/字体缺失/越界未做/未验证项"],
  "human_confirm": ["需人工确认的项"],
  "contract_answers": {},
  "contract_coverage": {"present": [], "missing": []},
  "verification": [
    {"check": "文字逐字符一致 / 语言版本 / 排版不遮挡 / 非目标未变", "result": "pass|fail", "detail": "..."}
  ],
  "run_meta": {"skill": "figure-text-corrector", "python": "...", "renderer": "...", "exit_code": 0}
}
```

## 3. labels_check.json（逐条核对）

```json
{
  "schema_version": "labels-check/v1",
  "case_id": "G04-R01",
  "labels": [
    {"id": "c1", "target": "原标签文字", "expected": "正确文字", "actual": "输出图中实际文字",
     "language": "zh|en|bilingual", "status": "ok | mismatch | unverified", "note": ""}
  ],
  "summary": {"total": 3, "ok": 2, "mismatch": 1, "unverified": 0}
}
```

- `actual` 是**视觉复核后**看到的真实文字，不是期望值；看不清/不确定标 `unverified` 并写 note。
- 每条修正都要有一条核对记录，数量与 corrections 一致；`summary` 与逐条 status 一致。

## 4. status 语义

| status | 何时使用 |
|---|---|
| `success` | 全部目标标签文字准确、语言版本正确、排版清楚、非目标未变、契约字段齐备 |
| `success_with_warnings` | 结果可用，但有非阻断警告（如个别标签位置微移、字体替换） |
| `partial` | 有部分改动完成，但某些标签未改/未验证 |
| `failed` | 原图不可读或关键标签无法修正 |
| `unable` | 输入缺失/工具缺失，无法开始 |

只有全部核对后才标 `success`；部分产物必须明确限制。不得编造「已核对」「已生成」等未完成的检查。
