# 运行时结果契约（result.json）

每个案例返回一份结构化结果 `/app/output/result.json`。必须逐字保留原 `output_contract` 的全部字段及 `case_id`；
未覆盖字段在 `contract_answers` 中直接给值，仍缺字段列入 `contract_coverage.missing` 并说明，不得留空装作完成。

## 1. 解析 output_contract

`/input/case.json` 中 `output_contract` 可能是三种形状，脚本与人工检查都兼容：

- **dict**：`{"figures": ..., "style_config": ...}` → 字段名即键；
- **list**：`["figures", "asset_map", ...]` → 每个元素是字段名；
- **`{"fields": [...]}`**：`{"fields": [{"name": "figures"}, ...]}` → 取每个元素的 `name`。

## 2. 固定字段（写满真实值）

```json
{
  "case_id": "原 case_id（如 01-01）",
  "status": "success | success_with_warnings | partial | failed | unable",
  "status_reason": "一句话说明为何是这个状态",
  "figures": [
    {"id": "series_a", "svg": "/app/output/figures/series_a.svg",
     "png": "/app/output/figures/series_a.png",
     "source_figure": "inputs/series/series_a.svg",
     "preserved": {"nodes": 0, "orientation": "LR", "labels_exact": true}}
  ],
  "style_config": "/app/output/style_config.json",
  "asset_map": "/app/output/asset_map.json",
  "artifacts": {"figures": [], "style_config": "...", "asset_map": "..."},
  "sources": [
    {"claim": "保留项/映射项", "source": "inputs/series/series_a.svg 或 case.json 字段",
     "value": "底层内容", "confidence": "exact | computed | inferred", "note": ""}
  ],
  "uncertainty": ["素材缺失/样式冲突/无法栅格化/未验证项"],
  "change_records": [
    {"anchor": "figure:element 或 file:line", "before": "...", "after": "...",
     "reason": "统一风格/术语规范", "diagnosis": "..."}
  ],
  "human_confirm": ["需人工确认的项"],
  "contract_answers": {"任意未覆盖契约字段": "真实值"},
  "contract_coverage": {"present": [], "missing": [], "check": {}},
  "verification": [
    {"check": "节点数一致/颜色来自 style_config/素材来自 asset_map/PNG 已生成", "result": "pass|fail", "detail": "..."}
  ],
  "run_meta": {
    "skill": "figure-style-unifier",
    "python": "...", "renderer": "rsvg-convert|cairosvg|inkscape|none",
    "command": "run_all.py ...", "exit_code": 0
  }
}
```

## 3. status 语义

| status | 何时使用 |
|---|---|
| `success` | 全部图内容保留、风格统一、契约字段齐备、核验通过 |
| `success_with_warnings` | 结果可用，但存在非阻断警告（如个别标签按 terms 改写、PNG 用降级渲染器） |
| `partial` | 有可交付的部分产物，但某些图/字段未完成或未验证；写明限制 |
| `failed` | 输入不可读或关键图无法重绘 |
| `unable` | 输入缺失/工具缺失，无法开始 |

只有全部核验后才标 `success`；部分产物必须明确限制。不得编造生成的图、版本、日志、哈希、运行结果或已完成的检查。

## 4. sources / change_records / verification

- `sources`：每个「保留项」「映射项」「术语改写」指向原图元素或 case 字段；`confidence=exact` 表示逐字保留，
  `computed` 表示由脚本核对，`inferred` 表示按规则推断，`assumed` 表示无来源须 `human_confirm`。
- `change_records`：记录每处「统一风格/替换素材/术语规范」的前后值、原因与对应对象；不静默改动。
- `verification`：逐条记录**实际执行过**的检查与结果，不写没做过的检查。

## 5. 交付物

- 统一后的图 `/app/output/figures/*.svg` + `*.png`；
- 样式配置 `/app/output/style_config.json`（可复用）；
- 素材对应 `/app/output/asset_map.json`（可复用）；
- 结果 `/app/output/result.json`（case_id + 契约字段 + 溯源 + 校验）。
