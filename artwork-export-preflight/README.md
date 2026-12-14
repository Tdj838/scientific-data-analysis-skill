# artwork-export-preflight

按给定技术要求（格式/物理尺寸/分辨率/颜色模式/压缩/字体/透明度/线宽/文件大小）从
matplotlib `make_figure()` 作图脚本导出 TIFF / PDF / EPS，并对真实输出文件逐项实测，
生成 `preflight.json`（required/measured/pass + all_pass）与 `result.json`。

## 它解决什么问题

科研图在作图软件里预览正常，导出后却可能边缘文字被裁、特殊符号缺失、物理尺寸/DPI/
颜色模式/压缩不符、字体未嵌入、线宽或文件大小超限。本 Skill 把这些导出参数与
「真实文件实测」固化成脚本，消除手工导出与人工核对。

## 核心机制

- 唯一入口脚本 `export_artwork.py`：导出 + 实测 + 写 preflight.json/result.json；
- 技术要求解析容错（同一指标支持多种字段名与单位写法）；
- 预检全部来自真实文件读取（TIFF 用 PIL；PDF 解压内容流读 MediaBox/颜色/线宽/背景填充；
  EPS 读 BoundingBox 与 PostScript 算子），不把要求值复制成实测值；
- 线宽/字体族这类只能从 `Figure` 对象得到的量，`source` 标 `figure`，其余标 `file`；
- 不谎报外部软件兼容、不伪造高分辨率。

## 目录

```
SKILL.md                             入口（name/description frontmatter）
SUBMISSION.md                        提交说明（好任务/好作品/好效果）
references/requirements-schema.md    技术要求 JSON 字段与单位换算
references/preflight-methods.md      各指标实测方法与判定规则
scripts/export_artwork.py            导出 + 预检入口脚本
scripts/check_result_contract.py     result.json 契约校验
```

## 调用方式（平台挂载后）

```bash
python3 /skills/weekly-skill/scripts/export_artwork.py \
    /input/requirements.json /input/plot_script.py /app/output \
    --case /input/case.json
python3 /skills/weekly-skill/scripts/check_result_contract.py \
    --case /input/case.json --result /app/output/result.json --out /app/output
```

## 输入/输出

- 输入：`requirements.json`、`plot_script.py`（提供 `make_figure()`）、`case.json`（可选）。
- 输出：目标格式图文件（`file_name` 指定）、`preflight.json`、`result.json`。

## 适用与限制

适用：从 matplotlib `make_figure()` 进入的图稿，导出 TIFF/PDF/EPS 并做文件级预检。
不适用：新增数据分析/重画内容；非 matplotlib 作图脚本；对 Adobe/Office/Ghostscript 等
外部软件兼容性的真实验证。TIFF 支持 RGB/Grayscale/CMYK；矢量格式（PDF/EPS）只保证 RGB。
