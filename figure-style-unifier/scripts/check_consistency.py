#!/usr/bin/env python3
"""Check cross-figure style/asset consistency.

Loads style_config.json and asset_map.json, then scans every .svg under the
figures directory and reports:
  - whether each file is a well-formed <svg> with a viewBox;
  - which hex colors / font-family values each file uses, and whether they are
    all declared in style_config;
  - whether the figures referenced by asset_map.mapping actually exist;
  - whether inline asset ids referenced in figures match asset_map.assets.

Exit: 0 all checks pass, 1 issues found, 2 inputs missing.
"""
import argparse
import json
import os
import re
import sys

HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
FONT_RE = re.compile(r"font-family\s*[:=]\s*['\"]?([^;'\"<>]+)", re.I)
FILL_STROKE_ATTR = re.compile(r"(?:fill|stroke)\s*[:=]\s*(#[0-9a-fA-F]{3,8})", re.I)


def load(p):
    if not p or not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def collect_declared(style, asset):
    colors, fonts = set(), set()
    if isinstance(style, dict):
        c = style.get("colors") or {}
        if isinstance(c, dict):
            for v in c.values():
                if isinstance(v, str) and v.startswith("#"):
                    colors.add(v.lower())
                elif isinstance(v, dict):  # nested extra colors
                    for vv in v.values():
                        if isinstance(vv, str) and vv.startswith("#"):
                            colors.add(vv.lower())
        objs = style.get("objects") or {}
        if isinstance(objs, dict):
            for o in objs.values():
                if isinstance(o, dict):
                    for k in ("fill", "stroke"):
                        if isinstance(o.get(k), str) and o[k].startswith("#"):
                            colors.add(o[k].lower())
        fonts.add(str(style.get("fonts", {}).get("family", "")).strip())
    fonts.discard("")
    asset_ids = set()
    if isinstance(asset, dict):
        asset_ids = set((asset.get("assets") or {}).keys())
    return colors, fonts, asset_ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", required=True)
    ap.add_argument("--asset", required=True)
    ap.add_argument("--figures", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    style = load(args.style)
    asset = load(args.asset)
    declared_colors, declared_fonts, asset_ids = collect_declared(style, asset)

    if not os.path.isdir(args.figures):
        print(json.dumps({"status": "figures_dir_missing", "path": args.figures}))
        return 2

    svg_files = sorted(f for f in os.listdir(args.figures) if f.lower().endswith(".svg"))
    if not svg_files:
        print(json.dumps({"status": "no_svg", "path": args.figures}))
        return 1

    per_file, issues = [], []
    for f in svg_files:
        p = os.path.join(args.figures, f)
        try:
            with open(p, "r", encoding="utf-8-sig", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            issues.append({"file": f, "check": "readable", "issue": str(e)})
            continue
        entry = {"file": f}
        entry["has_svg_root"] = "<svg" in text
        entry["has_viewbox"] = "viewBox" in text or "viewbox" in text
        used_colors = set(c.lower() for c in HEX_RE.findall(text))
        used_fonts = set(x.strip() for x in FONT_RE.findall(text))
        # ignore SVG's own structural values; report only genuinely used paint colors
        undeclared_colors = sorted(used_colors - declared_colors)
        undeclared_fonts = sorted(f for f in used_fonts if f and f not in declared_fonts)
        entry.update({"used_colors": sorted(used_colors),
                      "used_fonts": sorted(used_fonts),
                      "undeclared_colors": undeclared_colors,
                      "undeclared_fonts": undeclared_fonts})
        if not entry["has_svg_root"]:
            issues.append({"file": f, "check": "svg_root", "issue": "no <svg> root"})
        if not entry["has_viewbox"]:
            issues.append({"file": f, "check": "viewbox", "issue": "no viewBox"})
        if undeclared_colors:
            issues.append({"file": f, "check": "colors_in_style",
                           "issue": "colors not declared in style_config: %s" % ", ".join(undeclared_colors)})
        if undeclared_fonts:
            issues.append({"file": f, "check": "fonts_in_style",
                           "issue": "fonts not declared in style_config: %s" % ", ".join(undeclared_fonts)})
        per_file.append(entry)

    # asset_map.figure references
    mapping = (asset or {}).get("mapping") or []
    present = {os.path.splitext(f)[0] for f in svg_files}
    for m in mapping:
        if not isinstance(m, dict):
            continue
        for fig in (m.get("figures") or []):
            base = os.path.splitext(os.path.basename(str(fig)))[0]
            if base and base not in present:
                issues.append({"file": str(fig), "check": "asset_map_figure",
                               "issue": "figure referenced in asset_map.mapping not produced"})
        if m.get("asset") and m["asset"] not in asset_ids:
            issues.append({"file": str(m.get("object")), "check": "asset_map_asset",
                           "issue": "asset '%s' not declared in asset_map.assets" % m["asset"]})

    status = "pass" if not issues else "fail"
    report = {
        "status": status,
        "declared_colors": sorted(declared_colors),
        "declared_fonts": sorted(declared_fonts),
        "files": per_file,
        "issues": issues,
    }
    out_report = os.path.join(args.out, "consistency_report.json")
    with open(out_report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
