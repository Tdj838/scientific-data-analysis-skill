# figure-style-unifier

一个可复用的 Agent Skill：把「一批系列科研插图 + 对象说明 + 可用素材 + 参考样式」推进为**一套风格统一、
内容可复核、规则可复用**的可编辑 SVG 系列图，并交付 PNG 预览、素材对应关系（asset_map）与样式配置
（style_config），以及满足 `output_contract` 的 `result.json`。

## 它解决什么问题

- 系列图风格漂移：不同图配色/字体/线宽/图标各说各话；
- 内容失真：为美观丢失节点、改箭头方向、改标签；
- 不可复用：只交回图，没沉淀「对象→素材」映射与样式规则，下一张图又要重来。

## 核心机制

- **单一事实来源**：`style_config.json`（设计令牌）+ `asset_map.json`（对象→素材）全系列共用；
- **内容零篡改**：重绘只改视觉呈现，保留节点数量、布局朝向、连接与全部标签；
- **可编辑**：文字保持 `<text>`，图元按 `<g id>` 分组，素材内联、无外链；
- **机械检查**：契约检查 + 风格一致性检查由脚本完成，结果逐条落 `verification`。

## 目录

```
SKILL.md                      入口（name/description frontmatter）
SUBMISSION.md                 提交说明（好任务/好作品/好效果）
references/style-system.md    设计令牌与统一风格
references/asset-mapping.md   对象→素材映射与术语统一
references/svg-conventions.md SVG 重绘约定（内容零篡改）
references/result-contract.md result.json 契约
scripts/run_all.py            start / finalize 编排
scripts/check_result_contract.py   契约字段检查
scripts/check_consistency.py       风格/素材一致性检查
scripts/svg_to_png.py              SVG→PNG 栅格化（多渲染器回退）
```

## 调用方式（平台挂载后）

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start \
    --case /input/case.json --task /input/task.md \
    --root /input --work /app/work --out /app/output
# …模型按 SKILL.md 定令牌/映射并重绘各 SVG…
python3 "$SKILL_DIR/scripts/run_all.py" finalize \
    --case /input/case.json --task /input/task.md \
    --root /input --work /app/work --out /app/output
```

## 输入/输出

- 输入：`/input/case.json`、`task.md`、`inputs/series/*.svg`（图稿）、`style.json`、`assets_map.json`、
  素材 SVG、`terms.csv`（案例提供时）。
- 输出：`/app/output/figures/*.svg` + `*.png`、`/app/output/style_config.json`、
  `/app/output/asset_map.json`、`/app/output/result.json`。

## 适用与限制

适用：系列科研示意图（流程/通路/架构/机制）的素材复用与风格统一，以及新增/替换图稿的规则延续。
不适用：真实实验数据的统计图数值计算；无图形输入的纯写作/翻译。SVG 为内容事实来源；生图模型仅用于
案例明确要求时的 PNG 预览或风格迁移，不用于重画有精确内容要求的图。
