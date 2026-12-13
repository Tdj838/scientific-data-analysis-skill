# figure-style-unifier Skill — 提交说明

## 好任务：解决什么真实问题，为什么值得做

一篇论文或一套研究汇报里往往有十几张示意图：机制图、流程图、通路图、架构图。它们常由不同时间、不同工具、
甚至不同人绘制，结果是同类对象画法不一、配色随意、字体混杂；新增或替换其中一张图时，又得手工对齐视觉细节，
很难让整套图保持一致。这个问题的实质不是「缺一张好图」，而是**缺少一套可复用的规则**：哪些对象用哪个素材、
用哪套配色字体、对象怎么画，都没有被固化下来，导致每次出图都从零调。

现有生图/绘图 Agent 在这类任务上的常见失败有三类：一是**风格漂移**——每张图单独生成，色板、字体、线宽各说各话；
二是**内容失真**——为追求美观丢掉或改掉节点、箭头方向、标签；三是**不可复用**——只交回一张图，没有沉淀
「对象→素材」的对应关系和样式配置，下一张图又要重来。

本作品把这条高频、可检查的链路做成一个可复用的 Skill：把「盘点输入 → 统一风格（设计令牌）→ 对象↔素材映射 →
逐图重绘为可编辑 SVG → PNG 预览 → 一致性自检 → 结果契约」串成一个流程，用 `style_config.json` 与
`asset_map.json` 作为全系列的单一事实来源，新增/替换图稿时继续沿用已确认的规则。

## 好作品：方案怎么用、关键流程、输入输出与适用条件

**入口**：`SKILL.md`（含 `name`/`description` YAML frontmatter）。脚本与规则拆分为
`references/`（style-system、asset-mapping、svg-conventions、result-contract 四份规则）、
`scripts/`（`run_all.py` 编排、`check_result_contract.py` 契约检查、`check_consistency.py`
风格一致性检查、`svg_to_png.py` 栅格化）。

**输入**（以平台挂载为准）：`/input/case.json`（含 `case_id` 与 `output_contract`）、`task.md`，
以及 `inputs/series/` 下的系列图稿（`series_a.svg`、`series_b.svg`…）、`style.json`（样式要求）、
`assets_map.json`（对象→素材，案例提供时）、独立素材 SVG（如 `sample_tube.svg`）与 `terms.csv`（术语对照）。

**输出**（`/app/output/`）：统一后的 `figures/*.svg` 与 `figures/*.png`；可复用的 `style_config.json`
与 `asset_map.json`；满足 `output_contract` 的 `result.json`。

**关键流程**（3 条命令 + 模型重绘）：

1. `run_all.py start` 扫描 `/input` 按角色归类、写 `brief` 与 `result.json` 骨架（status=partial）；
2. 模型读 `brief`，按 `references/` 定风格令牌与素材映射，逐图重绘为 SVG（**内容零篡改**：保留节点数、
   布局朝向、标签与连接；**风格单一来源**：配色/字体/图标全部取自 style_config 与 asset_map）；
3. `run_all.py finalize` 跑契约检查与一致性检查，把结果合并进 `result.json`。

**适用条件**：以 SVG/位图/结构化描述给出的系列科研示意图（流程/通路/架构/机制）的素材复用与风格统一，
以及新增/替换图稿时的规则延续。**不适用**：真实实验数据的统计图（散点/柱状/折线）的数值计算；
没有图形输入的纯写作/翻译。SVG 是内容事实来源，生图模型仅用于案例明确要求时的 PNG 预览或风格迁移，
不用于重画有精确内容要求的图（避免丢节点、改标签）。

## 好效果：实际验证过什么、结果如何、还有哪些限制

以下为本作品**实际做过的验证**（自备合成案例，非平台正式评分）：

- **合成案例**：两张刻意不一致的流程草图（series_a 用蓝底/直角/4pt 描边/Arial，series_b 用橙底/圆角/2pt
  描边/Times），配一份 `style.json`（目标配色字体线宽）、两份素材 SVG（样品管、培养箱）与 `assets_map.json`。
- **扫描与分类**：`run_all.py start` 正确区分「系列图稿」与「独立素材」，产出 brief 与 partial 骨架。
- **风格统一与内容保留**：重绘后两张图统一为同一套令牌（`#2E6DA4/#5B9BD5/#222222/#404040`、Arial、1.5pt
  圆角），均保留 3 个节点、LR 朝向与全部标签，并把两个素材分别内联进对应图。
- **一致性检查**：`check_consistency.py` 对两张输出 SVG 逐色、逐字体比对，`undeclared_colors` 与
  `undeclared_fonts` 均为空，判定 pass；`check_result_contract.py` 对 `figures/style_config/asset_map`
  三个契约字段判定 pass，无缺失。
- **已知限制（诚实说明）**：① PNG 栅格化依赖本机渲染器（rsvg-convert/ImageMagick/Inkscape/cairosvg/Playwright
  之一）。验证机上未安装任何 SVG 渲染器，`svg_to_png.py` 正确返回「无渲染器」而非伪造 PNG，SVG 仍是完整交付物；
  平台容器若提供渲染器即可生成 PNG，否则按流程把「PNG 未生成」写入 `uncertainty`。② 本次验证在本地按 SKILL.md
  步骤人工执行，**未**经过平台 DeepSeek Harness 的真实运行与评分；Skill 对未见过案例的泛化，以平台实际评分为准。
  ③ 位图输入需要模型视觉转录，细节缺失时只能列入 `uncertainty`/`human_confirm`，不臆造。
