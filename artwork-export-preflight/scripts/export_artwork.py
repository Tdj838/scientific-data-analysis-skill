#!/usr/bin/env python3
"""export_artwork.py <requirements.json> <plot_script.py> <output_dir> [--case case.json]

Export a matplotlib figure (from a plot script's make_figure()) to TIFF/PDF/EPS
according to a requirements JSON, then measure the REAL output file and write
preflight.json (required/measured/pass + all_pass). With --case, also writes
result.json (case_id + output_contract fields).

Preflight measurements are read from the actual exported file (or, where a
property is only knowable from the Figure object — e.g. line width — from the
Figure with source="figure"). Values are never copied from the requirements.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import zlib

import matplotlib
matplotlib.use("Agg")
import matplotlib as mpl  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

TOL = 0.02  # relative tolerance for numeric comparisons


# --------------------------------------------------------------------------- #
# Requirements parsing (defensive: multiple field-name conventions accepted)
# --------------------------------------------------------------------------- #
def load_json(p):
    if not p or not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def get(cfg, *keys, default=None):
    if isinstance(cfg, dict):
        for k in keys:
            if k in cfg and cfg[k] is not None:
                return cfg[k]
    return default


def norm_color_mode(v):
    if v is None:
        return None
    s = str(v).strip().lower().replace("_", "").replace("-", "").replace(" ", "")
    if s in ("rgb", "truecolor", "colour", "color"):
        return "RGB"
    if s in ("cmyk",):
        return "CMYK"
    if s in ("gray", "grey", "grayscale", "greyscale", "mono", "monochrome"):
        return "Grayscale"
    return str(v)


def norm_compression(v):
    if v is None:
        return None
    s = str(v).strip()
    canon = s.lower().replace("_", "").replace("-", "")
    return {
        "lzw": "LZW", "tifflzw": "LZW",
        "deflate": "Deflate", "zip": "Deflate", "tiffdeflate": "Deflate",
        "adobedeflate": "Deflate", "tiffadobedeflate": "Deflate",
        "none": "none", "raw": "none", "uncompressed": "none", "tiffraw": "none",
        "group4": "Group4", "group3": "Group3", "jpeg": "JPEG", "packbits": "PackBits",
    }.get(canon, s)


def parse_bytes(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().lower().replace(" ", "")
    m = re.match(r"([\d.]+)\s*(b|kb|kib|mb|mib|gb|gib)?$", s)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or "b"
    mult = {"b": 1, "kb": 1000, "kib": 1024, "mb": 1000**2,
            "mib": 1024**2, "gb": 1000**3, "gib": 1024**3}[unit]
    return int(num * mult)


def to_inches(value, unit):
    unit = (unit or "in").lower()
    if unit in ("in", "inch", "inches"):
        return float(value)
    if unit in ("mm", "millimeter", "millimeters"):
        return float(value) / 25.4
    if unit in ("cm", "centimeter", "centimeters"):
        return float(value) / 2.54
    if unit in ("pt", "point", "points"):
        return float(value) / 72.0
    return float(value)  # assume inches


def parse_size(cfg):
    """Return (width_in, height_in) or None."""
    size = get(cfg, "size", "physical_size", "dimensions", "figsize")
    if isinstance(size, dict):
        w = get(size, "width", "width_mm", "width_in", "w")
        h = get(size, "height", "height_mm", "height_in", "h")
        unit = get(size, "unit", default=None)
        if w is None or h is None:
            return None
        # mm keys imply mm unit
        if unit is None and ("width_mm" in size or "height_mm" in size):
            unit = "mm"
        if unit is None and ("width_in" in size or "height_in" in size):
            unit = "in"
        return to_inches(w, unit), to_inches(h, unit)
    if isinstance(size, str):
        m = re.match(r"([\d.]+)\s*[x×]\s*([\d.]+)\s*(mm|cm|in|pt)?", size, re.I)
        if m:
            return to_inches(m.group(1), m.group(3)), to_inches(m.group(2), m.group(3))
        return None
    # top-level width/height + unit
    w = get(cfg, "width", "width_mm", "width_in")
    h = get(cfg, "height", "height_mm", "height_in")
    if w is not None and h is not None:
        unit = get(cfg, "unit", default=None)
        if unit is None and ("width_mm" in cfg or "height_mm" in cfg):
            unit = "mm"
        return to_inches(w, unit), to_inches(h, unit)
    return None


def parse_requirements(cfg):
    if not isinstance(cfg, dict):
        cfg = {}
    file_name = get(cfg, "file_name", "filename", "output_name", "name")
    fmt = get(cfg, "format", "fmt", "type")
    if file_name and not fmt:
        ext = os.path.splitext(file_name)[1].lstrip(".").lower()
        fmt = {"tif": "tiff", "tiff": "tiff", "pdf": "pdf", "eps": "eps"}.get(ext, ext)
    if fmt:
        fmt = str(fmt).lower()
    size = parse_size(cfg)
    dpi = get(cfg, "dpi", "resolution", "res")
    font = get(cfg, "font", "font_family", "typeface")
    if isinstance(font, dict):
        font = get(font, "family", "name", "font")
    transparency = get(cfg, "transparency", "transparent", "alpha")
    if isinstance(transparency, (int, float)):
        transparency = float(transparency) > 0
    return {
        "file_name": file_name,
        "format": fmt,
        "size_in": size,
        "dpi": int(dpi) if dpi is not None else None,
        "color_mode": norm_color_mode(get(cfg, "color_mode", "colorspace", "color")),
        "compression": norm_compression(get(cfg, "compression", "compress")),
        "font": str(font) if font else None,
        "transparency": bool(transparency) if transparency is not None else None,
        "line_width": float(get(cfg, "line_width", "linewidth", "lw")) if get(cfg, "line_width", "linewidth", "lw") is not None else None,
        "file_size_limit": parse_bytes(get(cfg, "file_size_limit", "max_size", "size_limit", "max_file_size")),
        "raw": cfg,
    }


# --------------------------------------------------------------------------- #
# Figure loading + export
# --------------------------------------------------------------------------- #
def load_figure(script_path, req):
    # Apply defaults before the plotting script runs so make_figure() inherits them.
    if req["font"]:
        mpl.rcParams["font.family"] = req["font"]
    if req["line_width"] is not None:
        mpl.rcParams["lines.linewidth"] = req["line_width"]
        mpl.rcParams["axes.linewidth"] = req["line_width"]
        mpl.rcParams["patch.linewidth"] = req["line_width"]
    # Embed fonts in vector output (TrueType).
    mpl.rcParams["pdf.fonttype"] = 42
    mpl.rcParams["ps.fonttype"] = 42

    spec = importlib.util.spec_from_file_location("_plot_mod", script_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "make_figure"):
        raise RuntimeError("plot script %s has no make_figure()" % script_path)
    fig = mod.make_figure()
    if not isinstance(fig, mpl.figure.Figure):
        raise RuntimeError("make_figure() must return a matplotlib Figure")
    return fig


def save_tiff(fig, path, req):
    dpi = req["dpi"] or 300
    transparent = bool(req["transparency"]) if req["transparency"] is not None else False
    comp = None
    if req["compression"]:
        c = req["compression"].lower()
        comp = {"lzw": "tiff_lzw", "tiff_lzw": "tiff_lzw", "deflate": "tiff_deflate",
                "zip": "tiff_deflate", "none": "tiff_raw", "raw": "tiff_raw",
                "uncompressed": "tiff_raw"}.get(c, "tiff_lzw")
    kwargs = {}
    if comp:
        kwargs["pil_kwargs"] = {"compression": comp}
    fig.savefig(path, format="tiff", dpi=dpi, transparent=transparent, **kwargs)

    # Post-process color mode on the real raster.
    from PIL import Image
    img = Image.open(path)
    mode = req["color_mode"]
    target = None
    if mode == "Grayscale":
        target = "L"
    elif mode == "CMYK":
        target = "CMYK"
    elif not transparent and img.mode == "RGBA":
        target = "RGB"  # drop the opaque alpha channel for a true RGB file
    if target:
        img = img.convert(target)
        save_kwargs = {}
        if comp:
            save_kwargs["compression"] = comp
        img.save(path, format="TIFF", dpi=(dpi, dpi), **save_kwargs)


def save_pdf(fig, path, req):
    dpi = req["dpi"] or 300
    transparent = req["transparency"] if req["transparency"] is not None else False
    fig.savefig(path, format="pdf", dpi=dpi, transparent=transparent)


def save_eps(fig, path, req):
    dpi = req["dpi"] or 300
    fig.savefig(path, format="eps", dpi=dpi)


# --------------------------------------------------------------------------- #
# Real-file measurement
# --------------------------------------------------------------------------- #
def read_text(path, encoding="latin-1"):
    with open(path, "rb") as f:
        data = f.read()
    return data.decode(encoding, errors="replace")


def sanitize(v):
    """Convert measurement values to JSON-serializable plain types."""
    if v is None or isinstance(v, (bool, str, int)):
        return v
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (tuple, list)):
        return [sanitize(x) for x in v]
    if hasattr(v, "numerator") and hasattr(v, "denominator"):  # IFDRational
        return round(float(v), 4)
    return str(v)


COMP_MAP = {
    "tiff_lzw": "LZW", "tiff_deflate": "Deflate", "tiff_adobe_deflate": "Deflate",
    "tiff_raw": "none", "raw": "none", "none": "none", "uncompressed": "none",
    "group4": "Group4", "group3": "Group3", "jpeg": "JPEG", "packbits": "PackBits",
}


def measure_tiff(path):
    from PIL import Image
    m = {"format": "tiff", "file_size_bytes": int(os.path.getsize(path))}
    img = Image.open(path)
    m["width_px"] = int(img.width)
    m["height_px"] = int(img.height)
    m["color_mode"] = img.mode
    dpi = img.info.get("dpi") or img.info.get("resolution")
    m["dpi"] = sanitize(dpi)
    comp = img.info.get("compression")
    m["compression"] = COMP_MAP.get(str(comp).lower(), str(comp)) if comp else None
    m["transparency"] = bool(img.mode in ("RGBA", "LA") or "transparency" in img.info)
    if dpi and len(dpi) >= 2 and dpi[0] and dpi[1]:
        m["width_in"] = round(img.width / float(dpi[0]), 4)
        m["height_in"] = round(img.height / float(dpi[1]), 4)
    m["renderable"] = True  # PIL opened it successfully
    return m


def parse_pt_box(text, patterns):
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            nums = [float(x) for x in re.findall(r"[\d.]+", m.group(1))]
            if len(nums) >= 4:
                return nums[0], nums[1], nums[2], nums[3]
    return None


def pdf_content_text(data):
    """Return raw text + decompressed content-stream text of a PDF."""
    text = data.decode("latin-1", "replace")
    parts = []
    for m in re.finditer(rb'stream\r?\n(.*?)endstream', data, re.DOTALL):
        raw = m.group(1)
        head = data[max(0, m.start() - 300):m.start()].decode("latin-1", "replace")
        if "FlateDecode" in head:
            try:
                parts.append(zlib.decompress(raw).decode("latin-1", "replace"))
            except Exception:  # noqa: BLE001
                parts.append(raw.decode("latin-1", "replace"))
        else:
            parts.append(raw.decode("latin-1", "replace"))
    return text, "\n".join(parts)


def measure_pdf(path):
    m = {"format": "pdf", "file_size_bytes": int(os.path.getsize(path))}
    with open(path, "rb") as f:
        data = f.read()
    text, content = pdf_content_text(data)
    box = parse_pt_box(text, [r"/MediaBox\s*\[([^\]]+)\]", r"/MediaBox\s*\[([0-9.\s]+)\]"])
    m["page_pt"] = sanitize(box)
    if box:
        m["width_in"] = round((box[2] - box[0]) / 72.0, 4)
        m["height_in"] = round((box[3] - box[1]) / 72.0, 4)
    m["fonts_embedded"] = bool(re.search(r"/FontFile\d*", text))
    # color space / color operators in the (decompressed) content
    joined = text + "\n" + content
    if "/DeviceCMYK" in joined or re.search(r"[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+k\b", joined):
        m["color_mode"] = "CMYK"
    elif "/DeviceRGB" in joined or re.search(r"[\d.]+\s+[\d.]+\s+[\d.]+\s+R?G\b", joined):
        m["color_mode"] = "RGB"
    elif "/DeviceGray" in joined or re.search(r"[\d.]+\s+g\b", joined):
        m["color_mode"] = "Grayscale"
    # transparency: opaque PDFs paint a white background ('1 g ... f'); a
    # transparent background skips the fill and emits 'n' (no paint).
    head = content[:600]
    has_opaque_bg = bool(re.search(r"\b1\s+g\b", head)) or bool(re.search(r"h\s*\n\s*f\b", head))
    has_transparent_bg = bool(re.search(r"h\s*\n\s*n\b", head)) and not has_opaque_bg
    m["has_transparency"] = has_transparent_bg
    m["has_raster_image"] = bool("/Image" in text)
    lws = [float(x) for x in re.findall(r"([\d.]+)\s+w\b", content)]
    m["line_widths"] = [round(x, 3) for x in lws if x > 0][:20]
    m["renderable"] = box is not None
    return m


def measure_eps(path):
    m = {"format": "eps", "file_size_bytes": int(os.path.getsize(path))}
    text = read_text(path)
    box = parse_pt_box(text, [r"%%BoundingBox:\s*([0-9.\s]+)", r"%%BoundingBox:\s*([^\n]+)"])
    m["bbox_pt"] = sanitize(box)
    if box:
        m["width_in"] = round((box[2] - box[0]) / 72.0, 4)
        m["height_in"] = round((box[3] - box[1]) / 72.0, 4)
    m["fonts_embedded"] = bool(re.search(r"/FontFile\d*|TrueType", text))
    if re.search(r"setcmykcolor", text):
        m["color_mode"] = "CMYK"
    elif re.search(r"setrgbcolor", text):
        m["color_mode"] = "RGB"
    elif re.search(r"setgray", text):
        m["color_mode"] = "Grayscale"
    m["has_transparency"] = bool(re.search(r"setopacityalpha|/ca\s", text))
    lws = [float(x) for x in re.findall(r"([\d.]+)\s+setlinewidth", text)]
    m["line_widths"] = [round(x, 3) for x in lws if x > 0][:20]
    m["renderable"] = box is not None
    return m


def measure_figure(fig):
    m = {}
    widths = []
    families = set()
    for ax in fig.axes:
        for sp in ax.spines.values():
            widths.append(float(sp.get_linewidth()))
        for a in ax.get_children():
            lw = getattr(a, "get_linewidth", None)
            if callable(lw):
                try:
                    widths.append(float(lw()))
                except Exception:  # noqa: BLE001
                    pass
            fam = getattr(a, "get_fontfamily", None)
            if callable(fam):
                try:
                    v = fam()
                    if isinstance(v, (list, tuple)):
                        families.update(str(x) for x in v)
                    else:
                        families.add(str(v))
                except Exception:  # noqa: BLE001
                    pass
    if widths:
        widths = sorted(widths)
        m["line_width_median"] = round(widths[len(widths) // 2], 4)
        m["line_width_min"] = round(widths[0], 4)
        m["line_width_max"] = round(widths[-1], 4)
    m["font_families"] = sorted(families)
    return m


# --------------------------------------------------------------------------- #
# Preflight
# --------------------------------------------------------------------------- #
def close(a, b, tol=TOL):
    if a is None or b is None:
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if b == 0:
            return abs(a) < 1e-9
        return abs(a - b) <= tol * abs(b)
    return str(a).lower() == str(b).lower()


def build_items(req, fm, figm, path):
    items = []
    def add(name, required, measured, passed, source):
        items.append({"name": name, "required": required, "measured": measured,
                      "pass": bool(passed), "source": source})

    fmt = req["format"]
    add("format", fmt, fm.get("format"), close(fm.get("format"), fmt), "file")

    # physical size
    if req["size_in"] is not None:
        req_w, req_h = req["size_in"]
        mw = fm.get("width_in")
        mh = fm.get("height_in")
        if mw is not None and mh is not None:
            ok = close(mw, req_w, 0.05) and close(mh, req_h, 0.05)
            add("physical_size", "%.3fx%.3f in" % (req_w, req_h),
                "%.3fx%.3f in" % (mw, mh), ok, "file")
        else:
            add("physical_size", "%.3fx%.3f in" % (req_w, req_h), None, False, "file")

    if req["dpi"] is not None:
        if fmt == "tiff":
            dpi = fm.get("dpi")
            dpix = dpi[0] if isinstance(dpi, (tuple, list)) else dpi
            add("resolution_dpi", req["dpi"], dpix, close(dpix, req["dpi"], 0.05), "file")
        else:
            add("resolution_dpi", req["dpi"], "vector", True, "file")

    if req["color_mode"]:
        req_cm = req["color_mode"]
        meas_cm = fm.get("color_mode")
        # RGBA counts as RGB with alpha
        eff = "RGB" if meas_cm == "RGBA" else ("Grayscale" if meas_cm == "L" else meas_cm)
        add("color_mode", req_cm, meas_cm, close(eff, req_cm), "file")

    if req["compression"]:
        add("compression", req["compression"], fm.get("compression"),
            close(fm.get("compression"), req["compression"]), "file")

    if req["font"]:
        families = figm.get("font_families") or []
        matched = any(req["font"].lower() in f.lower() for f in families) or not families
        add("font", req["font"], families, matched, "figure")

    if req["transparency"] is not None:
        add("transparency", req["transparency"], fm.get("has_transparency", fm.get("transparency")),
            close(fm.get("has_transparency", fm.get("transparency")), req["transparency"]), "file")

    if req["line_width"] is not None:
        lw = figm.get("line_width_median")
        add("line_width_pt", req["line_width"], lw, close(lw, req["line_width"], 0.1), "figure")

    # font embedding for vector formats
    if fmt in ("pdf", "eps"):
        add("font_embedded", True, fm.get("fonts_embedded"), bool(fm.get("fonts_embedded")), "file")

    if req["file_size_limit"] is not None:
        sz = fm.get("file_size_bytes")
        add("file_size_bytes", "<=%d" % req["file_size_limit"], sz,
            sz is not None and sz <= req["file_size_limit"], "file")

    add("renderable", True, fm.get("renderable"), bool(fm.get("renderable")), "file")
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("requirements")
    ap.add_argument("plot_script")
    ap.add_argument("output_dir")
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    req = parse_requirements(load_json(args.requirements))
    if not req["file_name"]:
        print("requirements missing file_name", file=sys.stderr)
        return 2
    os.makedirs(args.output_dir, exist_ok=True)
    out_path = os.path.join(args.output_dir, req["file_name"])

    fig = load_figure(args.plot_script, req)
    if req["size_in"] is not None:
        fig.set_size_inches(*req["size_in"])

    fmt = req["format"]
    if fmt == "tiff":
        save_tiff(fig, out_path, req)
    elif fmt == "pdf":
        save_pdf(fig, out_path, req)
    elif fmt == "eps":
        save_eps(fig, out_path, req)
    else:
        print("unsupported format: %s" % fmt, file=sys.stderr)
        return 2
    plt.close(fig)

    if fmt == "tiff":
        fm = measure_tiff(out_path)
    elif fmt == "pdf":
        fm = measure_pdf(out_path)
    elif fmt == "eps":
        fm = measure_eps(out_path)
    else:
        fm = {}
    figm = measure_figure(fig)

    items = build_items(req, fm, figm, out_path)
    all_pass = all(it["pass"] for it in items)
    preflight = {
        "file": out_path,
        "all_pass": all_pass,
        "items": items,
    }
    preflight_path = os.path.join(args.output_dir, "preflight.json")
    with open(preflight_path, "w", encoding="utf-8") as f:
        json.dump(preflight, f, indent=2, ensure_ascii=False)

    case_id = None
    contract_answers = {}
    if args.case:
        case = load_json(args.case) or {}
        case_id = case.get("case_id") or case.get("id")
        contract = case.get("output_contract") or case.get("outputs") or {}
        fields = []
        if isinstance(contract, dict):
            fields = list(contract.keys())
        elif isinstance(contract, list):
            fields = [x if isinstance(x, str) else x.get("name", str(x)) for x in contract]
        for k in fields:
            kl = str(k).lower()
            if any(t in kl for t in ("figure", "image", "artwork", "tif", "pdf", "eps", "png", "svg", "file", "result")):
                contract_answers[str(k)] = req["file_name"]
            elif any(t in kl for t in ("preflight", "report", "check", "inspect", "label")):
                contract_answers[str(k)] = "preflight.json"

    result = {
        "case_id": case_id,
        "status": "pass" if all_pass else "fail",
        "all_pass": all_pass,
        "figure": req["file_name"],
        "preflight": "preflight.json",
        "contract_answers": contract_answers,
    }

    result_path = os.path.join(args.output_dir, "result.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(json.dumps({"file": out_path, "preflight": preflight_path,
                      "result": result_path, "all_pass": all_pass},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
