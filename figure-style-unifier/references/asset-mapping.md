# 素材对应关系（asset_map）

`output/asset_map.json` 记录「语义对象 → 素材」的一一对应，是全系列素材复用的**单一事实来源**。

## 1. 结构

```json
{
  "schema_version": "asset-map/v1",
  "assets": {
    "<asset_id>": { "file": "assets/<file>", "kind": "svg|png|desc",
                    "role": "这个素材画的是什么/表示什么" }
  },
  "mapping": [
    { "object": "<语义角色>", "asset": "<asset_id>",
      "figures": ["fig_01", "fig_02"],
      "count": 2, "note": "" }
  ],
  "terms": [
    { "canonical": "规范写法", "variants": ["允许的变体"], "applies_to": ["fig_01"] }
  ]
}
```

## 2. 规则

- **一一对应**：同一语义角色全系列只映射到一种素材；换图不换素材。若某角色无现成素材，用统一画法绘制，
  `kind` 标 `desc` 并写清绘制配方，`file` 可空。
- **复用即内联**：素材是 SVG 文件时，把它的 `<path>`/`<g>` 内容内联进用到它的每张图（同一份内容），
  不重新画、不引用外部 URL；素材是位图时用 `<image>` 内嵌并在 `kind` 标 `png`。
- **figures 完整**：某角色出现在哪些图，`figures` 就列全；`count` 是该素材在图里出现的次数（用于核对「数量用对」）。
- **不写未用**：素材在某图未出现，就不写进该图的 mapping 条目，避免误导。
- **输入 assets_map.json**：直接采纳为 `assets`/`mapping` 基础，按实际图稿补齐、校验，冲突写 `uncertainty`。
- **terms（术语统一，case 提供 terms.csv 时）**：`canonical` 是全系列统一写法，`variants` 是输入图里出现过的
  变体；重绘时把变体标签改为 `canonical`，但不改变所指对象（不把「A」换成含义不同的「B」）。

## 3. 与 style_config 的分工

- `asset_map` 管「哪个对象用哪个素材、用几次、出现在哪」；
- `style_config` 管「这些对象画成什么颜色/字体/线宽/形状」；
- 两者都必须是单一事实来源，SVG 里不得出现这两份文件之外的颜色/字体/图标。
