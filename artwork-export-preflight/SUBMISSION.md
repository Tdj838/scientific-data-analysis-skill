# SUBMISSION.md

## 好任务

本 Skill 面向「科研图稿的规范导出与文件检查」：给定一个技术要求 JSON（目标文件名、
格式、物理尺寸、分辨率、颜色模式、压缩方式、字体、透明度、线宽、文件大小上限）和一个
提供 `make_figure()` 的 matplotlib 作图脚本，按规范导出 TIFF / PDF / EPS，并对**真实
生成的文件**逐项实测，产出 `preflight.json` 与 `result.json`。

- 典型输入：`requirements.json` + `plot_script.py`（`make_figure()` 返回 `Figure`）。
- 期望产出：指定名称与格式的图文件、`preflight.json`（required/measured/pass + all_pass）、
  符合平台约定的 `result.json`。
- 明确不处理：新增数据分析或重画科研内容；非 matplotlib 作图脚本（R / Inkscape 原生文件）；
  对 Adobe Illustrator / Office / Ghostscript 等外部软件兼容性的真实验证（本 Skill 只做
  文件级可读性与属性检查，不在未实际运行这些软件时宣称兼容）。

这个任务值得做，是因为科研图在预览里正常、导出后却可能出现边缘文字被裁、特殊符号缺失、
物理尺寸/DPI/颜色模式/压缩不符、字体未嵌入、线宽与文件大小超限等问题；把这些导出参数
与「真实文件实测」固化成可复用脚本，能直接消除手工导出与人工核对的返工。

## 好作品

入口 `SKILL.md` 指导 AI 四步执行：读 `case.json`/`requirements.json`/`plot_script.py` →
运行本包脚本 `export_artwork.py` → 契约检查 `check_result_contract.py` → 按 preflight
结果定位并修复失败项。各文件分工：

- `scripts/export_artwork.py`：唯一导出入口（调用方式 `export_artwork.py <要求.json>
  <作图脚本.py> <输出目录> [--case case.json]`）。解析容错的技术要求 → 加载 `make_figure()`
  → `set_size_inches` 定物理尺寸、`savefig(dpi=...)` 定分辨率、`pdf/ps.fonttype=42` 嵌入
  字体、PIL 后处理实现 TIFF 的 Grayscale/CMYK 与 RGB 去 alpha → **从真实文件实测**
  （TIFF 用 PIL；PDF 解压 FlateDecode 内容流读 MediaBox/颜色算子/线宽算子/背景填充；
  EPS 读 BoundingBox 与 PostScript 算子）→ 写 `preflight.json` 与 `result.json`。
- `scripts/check_result_contract.py`：校验 `result.json` 含 `case_id` 与每个
  `output_contract` 字段，并确认 path 型字段指向的文件真实存在。
- `references/requirements-schema.md`：技术要求字段的容错写法与单位换算。
- `references/preflight-methods.md`：每个指标的实测方法与判定规则（数值容差、颜色/压缩
  归一化、透明度与字体嵌入检测）。

复用到新案例：只需替换 `/input/requirements.json` 与 `/input/plot_script.py`，脚本不改。

## 好效果

我在本机用自备样例做了端到端验证（6 组要求，同一 `make_figure()` 线图）：

- TIFF + RGB + LZW + 85×50 mm + 300 dpi：`all_pass=true`，实测文件 1003×590 px、
  `dpi=(300,300)`、`compression=tiff_lzw`，实测尺寸 3.343×1.967 in（要求 3.346×1.969 in，
  容差内通过）；PIL 复开确认 mode=RGB、非白像素占比 6.8%（图内容完整）。
- TIFF + Grayscale + Deflate + 90×60 mm + 600 dpi：实测 mode=L、`dpi=600`、`Deflate`，通过。
- TIFF + CMYK + 80×40 mm（`physical_size` 字符串写法）+ none：实测 mode=CMYK、压缩 none，通过。
- PDF + RGB + 85×50 mm（不透明）：解析 `/MediaBox [0 0 240.912 141.768]` → 3.346×1.968 in，
  `/FontFile2` 字体嵌入为真，背景白底填充（非透明），通过。
- PDF + 透明背景：背景用 `n`（不填充）判定为透明，通过。
- EPS + 85×50 mm：解析 `%%BoundingBox`，字体嵌入为真，通过。

仍会失败/受限的情况（如实说明）：线宽与字体族只能从 `Figure` 对象读取（`source="figure"`），
不是从文件像素回测；PDF/EPS 的 CMYK/Grayscale 颜色模式受 matplotlib 后端限制，脚本对
TIFF 支持 RGB/Grayscale/CMYK，对矢量格式只保证 RGB（若要求矢量 CMYK，脚本会在预检中
如实标 `measured=RGB` 而不伪造）；PDF 透明度检测依赖「背景是否白底填充」这一启发式，
对非 matplotlib 生成的 PDF 不保证。以上限制都已写进 SKILL.md 与 preflight 的 `source` 标注。
