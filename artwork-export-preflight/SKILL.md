---
name: artwork-export-preflight
description: 按给定技术要求（格式/物理尺寸/分辨率/颜色模式/压缩/字体/透明度/线宽/文件大小）从 matplotlib 作图脚本导出 TIFF/PDF/EPS 图稿，并对真实输出文件逐项实测、生成 preflight.json 与 result.json。用于科研图稿的规范导出与文件检查。
---

# 规范导出与文件检查（artwork-export-preflight）

把「预览正常」的 matplotlib 图稿按交付规范导出为 TIFF / PDF / EPS，并**对真实生成的
文件**逐项实测检查，产出 `preflight.json`（required/measured/pass + all_pass）与符合
平台约定的 `result.json`。

## 输入（运行时由平台提供，路径以实际为准）

- `/input/case.json`：`case_id` 与 `output_contract`（用于写 result.json）。
- `/input/requirements.json`：技术要求（见 `references/requirements-schema.md`）。
- `/input/plot_script.py`：提供 `make_figure()`，返回 matplotlib `Figure`。
- 可能还有 `/input/task.md`（题面说明）。

## 执行步骤（必须按序）

1. **读输入**：读 `case.json`（拿 `case_id`、`output_contract`）、`requirements.json`、
   `plot_script.py`。用视觉或读源码确认 `plot_script.py` 里有 `make_figure()`。

2. **运行导出脚本**（本包自带，不要自行重写导出逻辑）：

   ```bash
   python3 /skills/weekly-skill/scripts/export_artwork.py \
       /input/requirements.json /input/plot_script.py /app/output \
       --case /input/case.json
   ```

   脚本会：解析技术要求 → 加载 `make_figure()` → 设物理尺寸/DPI/字体/线宽 →
   按格式与压缩导出 → **从真实文件实测**各指标 → 写 `preflight.json` 与 `result.json`。

3. **核对产物**：确认 `/app/output/` 下有：
   - 名为 requirements.json 中 `file_name` 的图文件（`.tif`/`.pdf`/`.eps`）；
   - `preflight.json`；
   - `result.json`。

   运行契约检查：

   ```bash
   python3 /skills/weekly-skill/scripts/check_result_contract.py \
       --case /input/case.json --result /app/output/result.json \
       --out /app/output
   ```

4. **若 preflight 有单项失败**：读 `preflight.json` 的 `items`，定位失败项，检查是
   技术要求解析问题还是导出参数问题；修正后重跑步骤 2，直到 `all_pass` 为真或确认
   失败项确有正当理由（此时在 result.json 中如实标注，不伪造 pass）。

5. **若契约检查失败**：按 `case.json` 的 `output_contract` 补齐 `result.json` 字段
   （图文件字段填 `file_name`，预检字段填 `preflight.json`），重新校验。

## 硬性规则（评测关键）

- **预检必须来自真实文件实测**：`preflight.json` 里的 `measured` 是脚本读真实输出文件
  得到的值（TIFF 用 PIL 读，PDF/EPS 读文件结构/内容流），**绝不把 requirements 里的
  要求值复制成 measured**。
- **线宽/字体**这类只能从 `Figure` 对象得到的量，`source` 标为 `figure`；能从文件读的
  （尺寸、DPI、色彩、压缩、字体嵌入、透明度、文件大小）一律 `source` 标为 `file`。
- **不谎报外部软件兼容**：没在某个外部软件里实测，就不在报告里写「已验证 X 软件兼容」。
- **不伪造高分辨率**：对栅格化输出，不得靠改 dpi 标签或简单插值放大来假装恢复原生细节；
  分辨率必须来自导出时的真实采样（`savefig(dpi=...)`）。
- **不改动科学内容**：`plot_script.py` 的数据、坐标轴、图例、连线逻辑不变，只做
  尺寸/DPI/字体/线宽/颜色模式/透明度/压缩/文件名这些导出层面的处理。

## 脚本分工

- `scripts/export_artwork.py`：唯一入口脚本，导出 + 实测 + 写 preflight.json/result.json。
  调用方式固定为 `export_artwork.py <要求.json> <作图脚本.py> <输出目录> [--case case.json]`。
- `scripts/check_result_contract.py`：校验 result.json 的 `case_id` 与每个
  `output_contract` 字段，并确认 path 型字段指向的文件存在于输出目录。
- `references/requirements-schema.md`：技术要求 JSON 的字段说明与容错写法。
- `references/preflight-methods.md`：每个指标的实测方法与判定规则。

## 适用与限制

- 适用：从 matplotlib `make_figure()` 进入的图稿，导出 TIFF/PDF/EPS 并做文件级预检。
- 不适用：新增数据分析/重画科研内容；非 matplotlib 作图脚本（如 R/Inkscape 原生文件）；
  需要真实验证外部排版/印刷软件兼容性的场合（本 Skill 只做文件级可读性与属性检查，
  不宣称 Adobe/Office 等软件兼容）。
