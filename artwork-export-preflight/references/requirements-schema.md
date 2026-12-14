# 技术要求 JSON 字段说明（requirements-schema）

导出脚本对字段名做了容错解析：同一指标支持多种常见写法。下面列出每个指标、含义、
支持的字段名与取值约定。**所有字段均可缺省**；缺省时该项不导出、不进预检判定。

| 指标 | 含义 | 字段名（任一） | 取值约定 |
|---|---|---|---|
| 目标文件名 | 导出文件全名 | `file_name` / `filename` / `output_name` | 含扩展名，如 `figure.tif` |
| 格式 | 导出格式 | `format` / `fmt` | `tiff` / `pdf` / `eps`；缺省时从 `file_name` 扩展名推断 |
| 物理尺寸 | 版面宽高 | `size` / `physical_size` / `dimensions`（对象或字符串）；或顶层 `width_mm`/`height_mm`、`width_in`/`height_in`、`width`/`height`+`unit` | 支持 `{"width":85,"height":50,"unit":"mm"}`、`"85x50 mm"`、`{"width_in":3.346,"height_in":1.969}` 等 |
| 分辨率 | 栅格 DPI | `dpi` / `resolution` / `res` | 整数，如 `300`；仅对 TIFF 实测判定，PDF/EPS 记 `vector` |
| 颜色模式 | 色彩空间 | `color_mode` / `colorspace` / `color` | `RGB` / `CMYK` / `Grayscale` |
| 压缩方式 | TIFF 压缩 | `compression` / `compress` | `LZW` / `Deflate` / `none` 等 |
| 字体 | 字体族 | `font` / `font_family` / `typeface`（字符串或 `{"family":...}`） | 如 `Arial`、`DejaVu Sans` |
| 透明度 | 透明背景 | `transparency` / `transparent` / `alpha` | 布尔；数值 >0 视为 true |
| 线宽 | 线宽(pt) | `line_width` / `linewidth` / `lw` | 数值，如 `1.5` |
| 文件大小上限 | 字节上限 | `file_size_limit` / `max_size` / `size_limit` / `max_file_size` | 整数（字节）或 `"5 MB"` 字符串 |

## 尺寸单位换算

脚本内部统一换算成英寸后 `fig.set_size_inches()`：
- `mm` → 英寸：`value / 25.4`
- `cm` → 英寸：`value / 2.54`
- `pt` → 英寸：`value / 72`
- 缺省单位按英寸。

## 导出行为

- **TIFF**：`savefig(format="tiff", dpi=..., pil_kwargs={"compression": ...})`；
  颜色模式 `Grayscale`/`CMYK` 用 PIL 把 RGB 栅格再转 `L`/`CMYK` 后保存（保 dpi 与压缩）。
- **PDF/EPS**：矢量导出；`pdf.fonttype=42`、`ps.fonttype=42` 嵌入 TrueType 字体；
  `transparent` 透传给 `savefig`。
- 物理尺寸用 `fig.set_size_inches()` 精确设置，**不使用 `bbox_inches='tight'`**，
  避免边缘文字被裁或尺寸偏离要求。
