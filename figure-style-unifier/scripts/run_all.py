#!/usr/bin/env python3
"""Orchestrator for the figure-style-unifier skill.

start    — deterministic input scan + classification + result.json skeleton.
finalize — run the contract checker and the style/asset consistency checker,
           then merge their reports into result.json.

All writes go under --work and --out; the input root is read-only.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

CONFIG_NAMES = {"case.json", "task.md", "task.txt", "resources.yaml", "style.json"}


def log(m):
    sys.stderr.write("[run_all] %s\n" % m)


def load_json(p):
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def read_text(p, maxlen=200000):
    try:
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read(maxlen)
    except OSError:
        return ""


def classify(rel, name):
    low = name.lower()
    if low in CONFIG_NAMES:
        return "config"
    if low in ("assets_map.json", "asset_map.json") or "asset_map" in low or "assets_map" in low:
        return "asset-map"
    if low.startswith("terms") and low.endswith(".csv"):
        return "terms"
    if low.endswith(".svg"):
        # Figures in this challenge are named `series_*`; standalone icon SVGs
        # (sample_tube.svg, incubator.svg, plate_reader.svg, ...) are assets.
        # The LLM can still re-classify via brief.md if a case deviates.
        if name.lower().startswith("series"):
            return "figure"
        return "asset"
    if low.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        return "reference-image"
    return "other"


def scan(root):
    sources = []
    if not os.path.isdir(root):
        return sources
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(dirpath, f)
            try:
                rel = os.path.relpath(p, root).replace(os.sep, "/")
                size = os.path.getsize(p)
            except OSError:
                continue
            sources.append({"path": p, "rel": rel, "name": f,
                            "bytes": size, "role": classify(rel, f)})
    return sources


def cmd_start(args):
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.out, exist_ok=True)
    os.makedirs(os.path.join(args.out, "figures"), exist_ok=True)
    srcs = scan(args.root)
    case = load_json(args.case)
    task_text = read_text(args.task)
    case_id = None
    contract = None
    if isinstance(case, dict):
        case_id = case.get("case_id") or case.get("id")
        contract = case.get("output_contract", case.get("outputs"))

    figures = [s["rel"] for s in srcs if s["role"] == "figure"]
    assets = [s["rel"] for s in srcs if s["role"] == "asset"]
    style_files = [s["rel"] for s in srcs if s["role"] == "config" and s["name"].lower() == "style.json"]
    asset_maps = [s["rel"] for s in srcs if s["role"] == "asset-map"]
    terms = [s["rel"] for s in srcs if s["role"] == "terms"]

    brief = {
        "case_id": case_id,
        "task_text": task_text[:6000],
        "output_contract": contract,
        "figures": figures,
        "assets": assets,
        "style_files": style_files,
        "asset_maps": asset_maps,
        "terms": terms,
        "sources": srcs,
    }
    with open(os.path.join(args.work, "brief.json"), "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)
    with open(os.path.join(args.work, "brief.md"), "w", encoding="utf-8") as f:
        f.write("# case brief\ncase_id: %s\n\n" % case_id)
        f.write("## task\n" + task_text[:4000] + "\n\n")
        f.write("## contract\n" + json.dumps(contract, ensure_ascii=False, indent=2) + "\n\n")
        f.write("## figures\n")
        for x in figures:
            f.write("- %s\n" % x)
        f.write("\n## assets\n")
        for x in assets:
            f.write("- %s\n" % x)
        f.write("\n## style / asset-map / terms\n")
        for x in style_files + asset_maps + terms:
            f.write("- %s\n" % x)
        f.write("\n## all files\n")
        for s in srcs:
            f.write("- [%s] %s (%d bytes)\n" % (s["role"], s["rel"], s["bytes"]))

    result = {
        "case_id": case_id,
        "status": "partial",
        "status_reason": "start: 已扫描输入并建立工作区，图稿重绘待完成",
        "figures": [],
        "style_config": os.path.join(args.out, "style_config.json"),
        "asset_map": os.path.join(args.out, "asset_map.json"),
        "artifacts": {},
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "human_confirm": [],
        "contract_answers": {},
        "contract_coverage": {"present": [], "missing": []},
        "verification": [],
        "run_meta": {
            "skill": "figure-style-unifier",
            "figures_found": figures,
            "assets_found": assets,
            "note": "自动骨架；请按 SKILL.md 完成重绘后更新",
        },
    }
    _write_result(args.out, result)
    _write_json(os.path.join(args.work, "sources.json"), srcs)
    # Seed empty, schema-complete style/asset files so the LLM always has the shape.
    _write_json(os.path.join(args.out, "style_config.json"), {
        "schema_version": "figure-style/v1", "name": "", "source": "default",
        "colors": {}, "fonts": {}, "stroke": {}, "objects": {}, "layout": {},
    })
    _write_json(os.path.join(args.out, "asset_map.json"), {
        "schema_version": "asset-map/v1", "assets": {}, "mapping": [], "terms": [],
    })
    print(json.dumps({"status": "started", "case_id": case_id,
                      "figures": figures, "assets": assets,
                      "result": os.path.join(args.out, "result.json")},
                     ensure_ascii=False, indent=2))
    return 0


def cmd_finalize(args):
    result_path = os.path.join(args.out, "result.json")
    result = load_json(result_path) or {}

    r1 = subprocess.run(
        [sys.executable, os.path.join(SKILL_DIR, "scripts", "check_result_contract.py"),
         "--case", args.case, "--result", result_path, "--check-files"],
        capture_output=True, text=True, errors="replace")
    r2 = subprocess.run(
        [sys.executable, os.path.join(SKILL_DIR, "scripts", "check_consistency.py"),
         "--style", os.path.join(args.out, "style_config.json"),
         "--asset", os.path.join(args.out, "asset_map.json"),
         "--figures", os.path.join(args.out, "figures"),
         "--out", args.out],
        capture_output=True, text=True, errors="replace")

    coverage = result.setdefault("contract_coverage", {})
    if r1.stdout.strip():
        try:
            coverage["check"] = json.loads(r1.stdout)
        except Exception:  # noqa: BLE001
            coverage["check"] = {"raw": r1.stdout}
    consistency = None
    if r2.stdout.strip():
        try:
            consistency = json.loads(r2.stdout)
        except Exception:  # noqa: BLE001
            consistency = {"raw": r2.stdout}
    result.setdefault("run_meta", {})["finalize"] = {
        "contract_exit_code": r1.returncode,
        "consistency_exit_code": r2.returncode,
        "consistency": consistency,
    }
    _write_result(args.out, result)
    print(json.dumps({"contract": (json.loads(r1.stdout) if r1.stdout.strip() else None),
                      "consistency": consistency}, ensure_ascii=False, indent=2))
    return 0  # finalize itself does not hard-fail


def _write_result(out, result):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)


def _write_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("start", "finalize"):
        sp = sub.add_parser(name)
        sp.add_argument("--case", default="/input/case.json")
        sp.add_argument("--task", default="/input/task.md")
        sp.add_argument("--root", default="/input")
        sp.add_argument("--work", default="/app/work")
        sp.add_argument("--out", default="/app/output")
    args = ap.parse_args()
    if args.cmd == "start":
        return cmd_start(args)
    return cmd_finalize(args)


if __name__ == "__main__":
    sys.exit(main())
