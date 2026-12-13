---
name: figure-style-unifier
description: >-
  系列科研插图（示意图、流程图、通路图、架构图等）的素材复用与风格统一。读取 /input 中的
  图稿、对象说明、可用素材与参考样式，抽取或采纳统一的设计令牌（配色/字体/线宽/对象画法/图标），
  建立「对象→素材」的对应关系，把每张图重绘为可编辑 SVG（严格保留节点数量、布局朝向、标签与全部
  科学内容），并输出 PNG 预览、可复用的素材对应关系（asset_map）与样式配置（style_config），以及
  满足 output_contract 的 result.json。新增或替换图稿时，继续沿用已确认的素材与样式规则。
  触发：系列图、科研插图、示意图、流程图、通路图、架构图、素材复用、风格统一、图标/配色/字体统一、
  SVG 出图、figure style、scientific illustration。不触发：真实实验数据的统计图（散点/柱状/折线的
  数值计算），或没有图形输入的纯写作/翻译任务。
---

# 系列科研插图的素材复用与风格统一

把「一批图稿 + 对象说明 + 可用素材 + 参考样式」推进为**一套风格统一、内容可复核、规则可复用**的
系列插图：盘点输入 → 建立统一风格（设计令牌）→ 建立对象↔素材映射 → 逐图重绘为可编辑 SVG →
生成 PNG 预览 → 一致性自检 → 写 result.json。先完整阅读本文件；正式案例再按需读
`references/` 下的 `style-system.md`、`asset-mapping.md`、`svg-conventions.md`、`result-contract.md`。

## 目标与总原则（先读，再动手）

交付**真实落盘、内容可复核**的图，而不是「看起来风格统一、内容却丢了」的图。核心纪律：

1. **逐条读输入与契约。** 读 `/input/case.json`、`task.md`（通常 `/input/task.md`，以实际为准）、
   实际图稿与素材文件、`environment/resources.yaml`（提供时）。提取 `case_id`、`output_contract`、
   图稿清单、对象清单、可用素材清单、样式要求、以及「新增/替换哪张图」。实际文件是唯一事实依据，
   不依据错误的领域标签补造图元。
2. **先落盘。** 原输入只读；在 `/app/work` 建副本与中间产物，最终产物放 `/app/output`。
   第一步用脚本写诚实的 `result.json` 骨架（status=partial），之后每形成可用产物就更新。
   900 秒内优先保证「图正确 + 风格统一 + 契约字段齐备」，再补说明与溯源。
3. **单一事实来源。** 所有图共用一份 `style_config.json`（配色/字体/线宽/对象画法）与一份
   `asset_map.json`（对象→素材）。任何一张图的视觉规则都从这两份文件取，不在图里临时改色/换字体。
4. **内容零篡改。** 原图的节点数量、每个节点的语义角色、连接关系、布局朝向（水平/垂直/左到右/
   上到下）、全部文字标签与图题必须保留。重绘只改「视觉呈现」，不改「图的内容」。
5. **诚实标注。** 素材缺失、参考样式冲突、无法栅格化 PNG、不确定的对应关系分别说明，不静默替换或掩盖。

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

1. 扫描 `/input`，按角色分类（case/task/figure/asset/reference/other），写 `work/sources.json`；
2. 汇总 `work/brief.md`：case_id、output_contract、图稿清单、素材清单、样式要求；
3. 生成 `output/result.json` 骨架，并创建空的 `output/style_config.json`、`output/asset_map.json`。

随后按顺序读写（模型请求主要用于「读任务、定令牌、建映射、核对内容」，脚本做机械步骤）：

| 步 | 动作 | 产出 |
|---|---|---|
| 2 | 读 `work/brief.md` 与 `work/sources.json`，逐一看清每张图的内容与每份素材 | 理解 |
| 3 | 确定统一风格，写设计令牌（采纳/抽取/默认，注明来源） | `output/style_config.json` |
| 4 | 确定对象↔素材映射，全系列一致 | `output/asset_map.json` |
| 5 | 逐图重绘为可编辑 SVG（保留内容，应用令牌与素材） | `output/figures/*.svg` |
| 6 | 生成 PNG 预览 | `output/figures/*.png` |
| 7 | 一致性自检 + 契约回填 + finalize | `output/result.json` |

**时间不够时的降级顺序**：先保证「每张图 SVG 内容正确 + 风格令牌统一」覆盖核心（覆盖"内容对、风格统一"），
再补 PNG 预览（覆盖"看得见"），最后补 asset_map/style_config 的逐条说明与契约回填（覆盖"可复用"）。
任何情况都不留空字段而不说明。

## 已知输入形态（本题系列图案例）

本题测试案例的输入目录通常为 `/input/inputs/series/`（以实际扫描结果为准），常见文件：

| 文件 | 含义 | 处理 |
|---|---|---|
| `series_a.svg`、`series_b.svg`、（`series_c.svg`…） | 待统一的系列图稿（SVG） | 读文本，保留结构，应用统一风格后重绘 |
| `style.json` | 明确的样式要求（配色/字体/线宽/画法） | 原样采纳为 style_config 的令牌 |
| `assets_map.json` | 对象→素材的对应关系 | 采纳并扩展为最终 asset_map |
| `sample_tube.svg`、`incubator.svg` 等独立 SVG | 可用素材（图标） | 内联进用到它的图，全系列同源复用 |
| `terms.csv` | 术语/标注对照表（可能含规范写法或替换关系） | 全系列统一标签用词，保留科学含义 |

这些文件名是**常见约定，不是硬编码**：`start` 扫描 `/input` 全目录按角色归类，不依赖具体文件名。
`case.json` 的 `case_id`（如 `01-01`）与 `output_contract` 是每案例必读字段；`turns`（如 `1`）表示单轮完成，
不要多次往返等待新输入。

## 输入识别与边界

1. **图稿来源可能是**：SVG 文件（直接读文本、保留图元与文字——本题主要形态）、PNG/JPEG 位图（用视觉能力
   仔细转录，不臆造看不清的细节）、或 case.json/task.md 里的结构化描述（节点清单 + 连接 + 布局）。三种来源
   都以「实际内容」为准；读不到就 `status=unable` 并说明缺什么，不猜内容。
2. **素材来源可能是**：SVG 图标文件（直接内联其 `<path>`/`<g>` 复用）、位图素材（用 `<image>` 嵌入并
   在 asset_map 标注）、或文字描述（按描述用统一画法绘制）。同一语义对象在全系列只能对应同一种素材。
3. **样式要求可能是**：显式令牌（色值/字体/线宽/画法）、参考图（从参考图抽取令牌）、或两者都没有
   （采用默认令牌并在 style_config 的 `source` 字段声明 `default`）。
4. **输出契约**：`output_contract` 可能是 dict、list 或 `{"fields":[...]}`，脚本三种都解析（见
   `references/result-contract.md`）。契约字段先按别名表回填，未覆盖字段在 `result.json` 的
   `contract_answers` 里直接给值；仍缺字段列入 `contract_coverage.missing`，不得留空装作完成。
5. **标签与内容冲突**：以实际图稿内容为准，并在 `uncertainty` 记录「标签与内容不一致」。

## 统一风格（style_config）

按 `references/style-system.md` 维护 `output/style_config.json`，至少含：

```json
{
  "schema_version": "figure-style/v1",
  "name": "本系列的风格名",
  "source": "explicit | extracted | default",
  "colors": { "primary": "#...", "secondary": "#...", "accent": "#...",
              "background": "#...", "text": "#...", "stroke": "#..." },
  "fonts": { "family": "...", "title_pt": 0, "label_pt": 0, "annotation_pt": 0 },
  "stroke": { "width_pt": 0, "join": "round", "cap": "round" },
  "objects": { "<对象类型>": { "shape": "rect|circle|rounded|none",
                              "fill": "#...", "stroke": "#...", "icon": "assets/<file>" } },
  "layout": { "orientation": "LR|RL|TB|BT|free", "spacing": 0 }
}
```

关键规则：

- 输入提供 `style.json` 时，**逐字段采纳其令牌**（缺失字段用参考图抽取或默认补足），`source` 标 `explicit`；
  输出的 `style_config.json` 是「最终可复用」的版本，与输入 `style.json` 同构但补齐全部令牌。
- 显式要求优先于参考图，参考图优先于默认；无论来源，**全系列共用这一份**，不逐图漂移。
- 颜色一律写十六进制，不写「蓝色」「浅蓝」等模糊词；字体给明确的 family 与字号（pt）。
- 同一对象类型（如「输入节点」「关键结果」）的 shape/fill/icon 全系列一致；不同语义用不同令牌且不混用。

## 素材对应关系（asset_map）

按 `references/asset-mapping.md` 维护 `output/asset_map.json`，至少含：

```json
{
  "schema_version": "asset-map/v1",
  "assets": { "<asset_id>": { "file": "assets/<file>", "kind": "svg|png|desc",
                              "role": "一句话说明" } },
  "mapping": [ { "object": "<语义角色>", "asset": "<asset_id>",
                 "figures": ["fig_01", "fig_02"] } ]
}
```

关键规则：`mapping` 是「语义角色→素材」的一一对应；同一角色出现多张图时 `figures` 全部列出；若某素材在
某图未用到，`mapping` 不写它，避免误导。素材复用 = 在每张用到该角色的图里内联**同一份**素材内容。
输入提供 `assets_map.json` 时，采纳其对应关系为基础，按实际图稿补齐/校验，输出为最终 `asset_map.json`。
输入提供 `terms.csv` 时，把其中的术语对照并入 asset_map 的 `terms` 段（规范写法 → 允许变体），并在重绘时
统一标签用词、保留科学含义（不改变所指对象）。

## 逐图重绘 SVG（内容零篡改）

按 `references/svg-conventions.md` 执行，硬规则：

1. **保留结构**：原图有几个节点/图元，重绘后必须同数量；连接关系与箭头方向不变；布局朝向不变
   （LR/RL/TB/BT 不翻转）；全部文字标签（含中文、上下标、单位、图题）逐字保留。
2. **只改视觉**：重绘时替换配色/字体/线宽/图标为 style_config 与 asset_map 规定的值，不增删图元。
3. **可编辑**：每个图元包在 `<g id="...">` 里；文字用 `<text>` 保留为文本，不转成路径/图片；
   颜色字体集中写在 `<style>` 或每个元素的属性里，且与 style_config 一致。
4. **可缩放**：根元素带 `viewBox`；物理尺寸写清楚（如单栏 85mm 宽）。
5. **无外链**：素材内联进 SVG，不用 `<image href="https://...">` 引用网络资源，保证离线打开。

生成图名约定：`output/figures/<fig_id>.svg`，PNG 同名为 `<fig_id>.png`。`<fig_id>` 从输入图名或
case.json 的图清单取；图清单缺失时按出现顺序 `fig_01、fig_02…` 命名，并在 result.json 记录对应关系。

## PNG 预览

对每个 SVG 生成同尺寸 PNG。优先用确定性栅格化（内容与 SVG 严格一致）：

```bash
# 依次尝试，用第一个可用的：
rsvg-convert -w 1600 "$svg" -o "$png" || \
convert -density 192 "$svg" "$png" || \
inkscape "$svg" --export-filename="$png" --export-width=1600 || \
python3 "$SKILL_DIR/scripts/svg_to_png.py" "$svg" "$png"
```

`svg_to_png.py` 会再尝试 cairosvg / Playwright 等；若全部不可用，脚本如实报错。此时按优先级降级：

1. 若环境提供生图模型：用「精确描述该 SVG 的结构与文字」的提示词生成 PNG **预览**，在 result.json 标注
   `model-generated`，并在 `verification`/`uncertainty` 写明「SVG 为内容事实来源，PNG 为模型预览」；
2. 若也无生图模型：SVG 仍是完整交付物，在 `uncertainty` 写明「PNG 未能生成（无渲染器）」。

**不要**把「未生成的 PNG」谎报为已生成，也不要用生图模型重画 SVG 冒充栅格化。

## 结果契约（result.json）

按 `references/result-contract.md` 维护 `/app/output/result.json`，逐字保留原 `output_contract` 的全部字段
及 `case_id`。核心字段：

- `status`：`success | success_with_warnings | partial | failed | unable`，由校验决定，不由乐观决定；
- `figures`：每张图的 `{id, svg, png, source_figure, preserved}`；
- `style_config`：`output/style_config.json` 的路径或内容；
- `asset_map`：`output/asset_map.json` 的路径或内容；
- `artifacts`：所有产物路径；
- `sources`：每个「保留项/映射项」定位到原图或 case 字段；
- `uncertainty`：缺失/冲突/未验证/降级项；
- `verification`：实际执行的检查逐条 pass/fail；
- `contract_answers` / `contract_coverage` / `run_meta`：契约回填与工具链记录。

## 验证与最终交付

1. **内容核验**：对照原图逐张检查节点数、连接、朝向、标签（模型逐张视觉核对，不写没看过的检查）。
2. **风格核验**：所有 SVG 实际使用的颜色/字体/图标与 style_config、asset_map 一致；脚本逐 token 扫描。
3. **契约检查**：更新 result.json 后运行：

```bash
python3 "$SKILL_DIR/scripts/check_result_contract.py" \
    --case /input/case.json --result /app/output/result.json --check-files
python3 "$SKILL_DIR/scripts/check_consistency.py" \
    --style /app/output/style_config.json --asset /app/output/asset_map.json \
    --figures /app/output/figures --out /app/output
```

4. 最终状态只有所有图内容、风格与契约均验证后才标 `success`；部分产物必须明确限制。不得编造
   生成的图、版本、哈希、运行结果或已完成的检查。

## 异常处理（Failure modes）

| 症状 | 动作 |
|---|---|
| 图稿/素材文件找不到 | `status=unable`，写明缺什么；不猜路径、不补造图元 |
| 位图看不清细节 | 转录能确定的，看不清的列入 `uncertainty` 或 `human_confirm` |
| 样式要求冲突（多个参考图不一致） | 以 case.json/task.md 明确指定者优先；仍冲突写 `uncertainty` 并选一个 |
| 素材与对象对不上 | 写 `human_confirm`，不强行对应 |
| 某素材缺失 | 该对象用统一画法绘制并在 asset_map 标注 `missing->drawn`，写 `uncertainty` |
| PNG 无法栅格化 | SVG 仍交付，PNG 缺失写 `uncertainty`；见「PNG 预览」 |
| 契约字段无法回填 | 列入 `contract_coverage.missing` 并说明，不留空装作完成 |
| 时间/预算不足 | 保留已落盘的 partial 产物，写清卡点与下一步 |

连续两次同一策略失败后停止重复，改读原始文件或请求人工方向。

## 预算与节奏（900 秒 / 64 次模型请求 / 单次 ≤16384 tokens）

- 1 次请求读契约与图清单，1 次 `start`，1–2 次定令牌与映射，每张图 1–2 次写 SVG + 核对，1 次 finalize；
- 脚本一次性产出扫描/骨架/栅格化/契约与一致性检查，模型请求主要用于「读图、定风格、写 SVG、核对内容」；
- 先落盘 partial，再增量完善；不要在 900 秒内追求额外装饰或反复调色。
