#!/usr/bin/env python3
"""Orchestrator for the figure-text-corrector skill.

start    — deterministic input scan + parse task/font/scope/terms + result.json skeleton.
finalize — run the contract checker and merge its report into result.json.

All writes go under --work and --out; the input root is read-only.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)


def log(m):
    sys.stderr.write("[run_all] %s\n" % m)


def load_json(p):
    if not p or not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def read_text(p, maxlen=200000):
    if not p or not os.path.exists(p):
        return ""
    try:
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read(maxlen)
    except OSError:
        return ""


def classify(name):
    low = name.lower()
    if low == "case.json":
        return "config"
    if low.startswith("task") and low.endswith((".md", ".txt")):
        return "task"
    if "font" in low and low.endswith(".json"):
        return "font-rules"
    if "capability" in low or "scope" in low:
        return "capability-scope"
    if low in ("terms.json", "terms_map.json", "term_map.json"):
        return "terms"
    if low.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        return "image"
    if low.endswith(".json"):
        return "json"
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
                            "bytes": size, "role": classify(f)})
    return sources


def cmd_start(args):
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.out, exist_ok=True)
    srcs = scan(args.root)
    case = load_json(args.case)
    task_text = read_text(args.task)
    case_id = None
    contract = None
    output_root = None
    if isinstance(case, dict):
        case_id = case.get("case_id") or case.get("id")
        contract = case.get("output_contract", case.get("outputs"))
        output_root = case.get("output_root", "/app/output")

    # Locate auxiliary inputs by role, falling back to the paths listed in case.json.
    def pick(role, listed_paths):
        for s in srcs:
            if s["role"] == role:
                return s["path"]
        for p in listed_paths or []:
            if os.path.exists(p):
                return p
        return None

    input_files = case.get("input_files", []) if isinstance(case, dict) else []
    listed = [f.get("path") for f in input_files if isinstance(f, dict)]

    font_path = pick("font-rules", listed)
    scope_path = pick("capability-scope", listed)
    terms_path = pick("terms", listed)
    images = [s["path"] for s in srcs if s["role"] == "image"]

    font_rules = load_json(font_path) if font_path else None
    scope = load_json(scope_path) if scope_path else None
    terms = load_json(terms_path) if terms_path else None

    brief = {
        "case_id": case_id,
        "output_contract": contract,
        "output_root": output_root,
        "task_text": task_text[:6000],
        "font_rules": font_rules,
        "capability_scope": scope,
        "terms": terms,
        "images": [os.path.relpath(i, args.root) for i in images],
        "sources": srcs,
    }
    with open(os.path.join(args.work, "brief.json"), "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)
    with open(os.path.join(args.work, "brief.md"), "w", encoding="utf-8") as f:
        f.write("# case brief\ncase_id: %s\n\n" % case_id)
        f.write("## task\n" + task_text[:4000] + "\n\n")
        f.write("## output_contract\n" + json.dumps(contract, ensure_ascii=False, indent=2) + "\n\n")
        f.write("## font_rules\n" + json.dumps(font_rules, ensure_ascii=False, indent=2) + "\n\n")
        f.write("## capability_scope\n" + json.dumps(scope, ensure_ascii=False, indent=2) + "\n\n")
        f.write("## terms\n" + json.dumps(terms, ensure_ascii=False, indent=2)[:6000] + "\n\n")
        f.write("## images\n")
        for i in images:
            f.write("- %s\n" % os.path.relpath(i, args.root))

    result = {
        "case_id": case_id,
        "status": "partial",
        "status_reason": "start: 已扫描输入并建立工作区，文字修正待完成",
        "figure": "figure.png",
        "labels_check": "labels_check.json",
        "artifacts": {},
        "corrections": [],
        "change_records": [],
        "uncertainty": [],
        "human_confirm": [],
        "contract_answers": {},
        "contract_coverage": {"present": [], "missing": []},
        "verification": [],
        "run_meta": {
            "skill": "figure-text-corrector",
            "images_found": [os.path.relpath(i, args.root) for i in images],
            "note": "自动骨架；请按 SKILL.md 完成修正后更新",
        },
    }
    _write_result(args.out, result)
    print(json.dumps({"status": "started", "case_id": case_id,
                      "images": [os.path.relpath(i, args.root) for i in images],
                      "font_rules": bool(font_rules), "terms": bool(terms),
                      "result": os.path.join(args.out, "result.json")},
                     ensure_ascii=False, indent=2))
    return 0


def cmd_finalize(args):
    result_path = os.path.join(args.out, "result.json")
    result = load_json(result_path) or {}
    r = subprocess.run(
        [sys.executable, os.path.join(SKILL_DIR, "scripts", "check_result_contract.py"),
         "--case", args.case, "--result", result_path, "--out", args.out],
        capture_output=True, text=True, errors="replace")
    coverage = result.setdefault("contract_coverage", {})
    if r.stdout.strip():
        try:
            coverage["check"] = json.loads(r.stdout)
        except Exception:  # noqa: BLE001
            coverage["check"] = {"raw": r.stdout}
    result.setdefault("run_meta", {})["finalize_exit_code"] = r.returncode
    _write_result(args.out, result)
    print(r.stdout)
    return 0  # finalize itself does not hard-fail


def _write_result(out, result):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)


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
