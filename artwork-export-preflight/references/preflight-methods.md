# 预检实测方法与判定规则（preflight-methods）

`preflight.json` 的每一项都含 `required`（要求值）、`measured`（实测值）、`pass`
（单项是否通过）与 `source`（`file` = 从真实文件读出，`figure` = 从 Figure 对象读出）。
`all_pass` 为所有单项 `pass` 的合取。

## 各指标实测方法

| 指标 | 实测来源 | 方法 |
|---|---|---|
| format | file | 由文件类型判定（tiff/pdf/eps） |
| physical_size | file | TIFF 用「像素 ÷ dpi」得英寸；PDF 解析 `/MediaBox`（pt/72）；EPS 解析 `%%BoundingBox`（pt/72） |
| resolution_dpi | file | TIFF 用 PIL 读 `info['dpi']`；PDF/EPS 为矢量，记 `vector` |
| color_mode | file | TIFF 用 PIL `mode`（RGB/RGBA/L/CMYK）；PDF 解压内容流读 `/DeviceRGB` 与 `rg/RG`、`k`、`g` 算子；EPS 读 `setrgbcolor/setgray/setcmykcolor` |
| compression | file | TIFF 用 PIL `info['compression']`（归一化为 LZW/Deflate/none 等） |
| font | figure | 遍历图内 Text 艺术家读 `get_fontfamily()`（列表展开） |
| font_embedded | file | PDF/EPS 检查 `/FontFile*` 或 `TrueType` 字体定义 |
| transparency | file | TIFF 看 mode 是否含 alpha（RGBA/LA）；PDF 检查背景是否用 `n`（不填充）而非 `1 g … f`（白底填充） |
| line_width_pt | figure | 遍历 Spines/Line2D 等读 `get_linewidth()`，取中位数 |
| file_size_bytes | file | `os.path.getsize` |
| renderable | file | TIFF 能被 PIL 打开；PDF/EPS 能解析出页面/边界框 |

## 判定规则

- 数值比较用相对容差（尺寸 5%、DPI 5%、线宽 10%），避免浮点/点阵取整的假失败。
- 布尔比较严格相等（透明、字体嵌入）。
- 颜色模式 `RGBA` 视作 `RGB`+alpha；`L` 视作 `Grayscale`。
- 压缩名归一化后比较（`lzw`/`tiff_lzw` → `LZW`，`raw`/`none`/`uncompressed` → `none`）。

## 诚实性原则

- 只写「从真实文件/Figure 实际读到的值」；测不到的指标宁可标 `source` 并写 null，也不
  照抄要求值。
- PDF 内容流默认被 FlateDecode 压缩，脚本用 zlib 解压后再读颜色/线宽算子——这是对真实
  文件内容的实测，不是改文件头。
- 不在预检报告中声称「已在 Adobe Illustrator / Office / Ghostscript 中验证兼容」，
  除非确实运行过（本 Skill 默认不运行这些外部软件）。
