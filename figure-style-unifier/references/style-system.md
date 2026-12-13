# 统一风格与设计令牌（style_config）

`output/style_config.json` 是全系列视觉规则的**单一事实来源**。任何一张图都从这里取配色/字体/线宽/对象画法，
不允许在图里临时改值。

## 1. 令牌来源的优先级

1. **显式**（`explicit`）：输入 `style.json` 或 case.json/task.md 明确给出的色值、字体、线宽、画法 → 逐字段采纳。
2. **抽取**（`extracted`）：给定参考图、无显式令牌时 → 从参考图读出主色/辅色/字体/线宽/对象形状，写成令牌，
   并注明从哪张参考图抽取。
3. **默认**（`default`）：两者都没有 → 用下方默认令牌，并在 `source` 标 `default`、在 `uncertainty` 说明。

冲突时：显式 > 抽取 > 默认。多个参考图不一致时，以 case.json/task.md 指定的为准；仍冲突则选一个并写 `uncertainty`。

## 2. 必填字段

```json
{
  "schema_version": "figure-style/v1",
  "name": "风格名（短，可空）",
  "source": "explicit | extracted | default",
  "source_note": "来自 style.json / 来自参考图 X / 默认",
  "colors": { "primary": "#hex", "secondary": "#hex", "accent": "#hex",
              "background": "#hex", "text": "#hex", "stroke": "#hex",
              "extra": { "任意命名色": "#hex" } },
  "fonts": { "family": "字体族名", "title_pt": 0, "label_pt": 0, "annotation_pt": 0 },
  "stroke": { "width_pt": 0, "join": "round|miter|bevel", "cap": "round|butt|square" },
  "objects": { "<对象类型>": { "shape": "rect|circle|rounded|ellipse|none",
                              "fill": "#hex", "stroke": "#hex", "stroke_width_pt": 0,
                              "icon": "assets/<file> 或 null" } },
  "layout": { "orientation": "LR|RL|TB|BT|free", "spacing": 0 }
}
```

## 3. 令牌书写规则

- 颜色一律 `#RRGGBB` 十六进制；不写「蓝色」「浅蓝」「暖色」等模糊词。若输入 `style.json` 用了命名色（如 `blue`），
  转成确定的十六进制（记录在 `source_note`），保证 SVG 里可写死。
- 字体给明确的 family（如 `Arial`、`Helvetica`、`sans-serif`），字号统一用 pt；标题/标签/注释三级分开。
- 线宽统一写 pt；`join`/`cap` 全系列一致（推荐 `round`）。
- `objects` 按**语义对象类型**定义，不按具体节点实例：例如「输入」「步骤」「结果」「容器」各一个条目。
  同一语义类型全系列用同一 shape/fill/icon。

## 4. 默认令牌（当无显式/参考时）

```json
{
  "source": "default",
  "colors": { "primary": "#2E6DA4", "secondary": "#5B9BD5", "accent": "#C00000",
              "background": "#FFFFFF", "text": "#222222", "stroke": "#404040" },
  "fonts": { "family": "Arial, Helvetica, sans-serif", "title_pt": 16, "label_pt": 12, "annotation_pt": 10 },
  "stroke": { "width_pt": 1.5, "join": "round", "cap": "round" }
}
```

## 5. 生图模型用法（仅当案例明确要求）

- **不**用生图模型重画「有精确内容要求」的图（会丢节点/改标签）；精确结构一律手写 SVG。
- 若案例要求「参考图风格迁移」或「位图渲染」，可用生图模型出 PNG 预览，但把 SVG 作为内容事实来源，
  PNG 标注 `model-generated`，并在 `verification`/`uncertainty` 说明「SVG 为准确版，模型图仅作风格预览」。
- 生图提示词必须把 `style_config` 的令牌与 `asset_map` 的素材描述**原文**贴进去，禁止只写「统一风格」。
