#!/usr/bin/env python3
"""Orchestrator for the scientific-data-analysis skill.

start    — deterministic input scan + copy + field dictionary + result skeleton.
analyze  — run the analysis pipeline on the detected data file.
finalize — contract check + assemble the final result.json.

All writes go under --work and --out; the input root is read-only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

DATA_EXT = (".csv", ".tsv", ".txt", ".data", ".dat", ".table")
DB_EXT = (".sqlite", ".sqlite3", ".db")


def log(m):
    sys.stderr.write(f"[run_all] {m}\n")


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
            low = f.lower()
            role = "other"
            if low in ("case.json", "task.md", "task.txt", "resources.yaml"):
                role = "config"
            elif any(low.endswith(e) for e in DB_EXT):
                role = "database"
            elif any(low.endswith(e) for e in DATA_EXT):
                role = "data"
            sources.append({"path": p, "rel": rel, "name": f,
                            "bytes": size, "role": role})
    return sources


def find_data(sources):
    dbs = [s for s in sources if s["role"] == "database"]
    data = [s for s in sources if s["role"] == "data"]
    return data, dbs


def cmd_start(args):
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.out, exist_ok=True)
    srcs = scan(args.root)
    case = load_json(args.case)
    task_text = read_text(args.task)
    case_id = None
    contract = None
    if isinstance(case, dict):
        case_id = case.get("case_id") or case.get("id")
        contract = case.get("output_contract", case.get("outputs"))

    data_files, db_files = find_data(srcs)
    data_choice = None
    if db_files:
        data_choice = {"path": db_files[0]["path"], "kind": "database"}
    elif data_files:
        data_choice = {"path": data_files[0]["path"], "kind": "data"}

    brief = {
        "case_id": case_id,
        "task_text": task_text[:6000],
        "output_contract": contract,
        "sources": srcs,
        "data_files": [s["rel"] for s in data_files],
        "db_files": [s["rel"] for s in db_files],
        "data_choice": data_choice,
    }
    with open(os.path.join(args.work, "brief.md"), "w", encoding="utf-8") as f:
        f.write(f"# case brief\ncase_id: {case_id}\n\n")
        f.write("## task\n" + task_text[:4000] + "\n\n")
        f.write("## contract\n" + json.dumps(contract, ensure_ascii=False, indent=2) + "\n\n")
        f.write("## data\n" + json.dumps(data_choice, ensure_ascii=False, indent=2) + "\n")
        f.write("\n## materials\n")
        for s in srcs:
            f.write(f"- [{s['role']}] {s['rel']} ({s['bytes']} bytes)\n")

    result = {
        "case_id": case_id,
        "status": "partial",
        "status_reason": "start: 已扫描输入并建立工作区，分析待完成",
        "artifacts": {},
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "human_confirm": [],
        "contract_answers": {},
        "contract_coverage": {"present": [], "missing": []},
        "verification": [],
        "run_meta": {
            "skill": "scientific-data-analysis",
            "data_choice": data_choice,
            "note": "自动骨架；请按 SKILL.md 完成分析后更新",
        },
    }
    _write_result(args.out, result)
    _write_json(os.path.join(args.work, "sources.json"), srcs)
    print(json.dumps({"status": "started", "case_id": case_id,
                      "data_choice": data_choice,
                      "result": os.path.join(args.out, "result.json")},
                     ensure_ascii=False, indent=2))
    return 0


def cmd_analyze(args):
    data_choice = None
    srcs = scan(args.root)
    data_files, db_files = find_data(srcs)
    if db_files:
        data_choice = (db_files[0]["path"], "db")
    elif data_files:
        data_choice = (data_files[0]["path"], "data")
    if not data_choice:
        _set_status(args.out, "failed", "未找到可用数据文件")
        return 3

    path, kind = data_choice
    cmd = [sys.executable, os.path.join(SKILL_DIR, "scripts", "analyze.py"),
           "--out", args.out]
    if kind == "db":
        cmd += ["--db", path]
        if args.table:
            cmd += ["--table", args.table]
    else:
        cmd += ["--data", path]
    if args.group:
        cmd += ["--group", args.group]
    if args.target:
        cmd += ["--target", args.target]
    if args.drop_missing:
        cmd.append("--drop-missing")
    if args.drop_outliers:
        cmd.append("--drop-outliers")
    if args.corr:
        cmd += ["--corr", args.corr]

    r = subprocess.run(cmd)
    # merge analysis payload into result.json
    payload = load_json(os.path.join(args.out, "analysis_result.json"))
    result = load_json(os.path.join(args.out, "result.json")) or {}
    if isinstance(result, dict) and isinstance(payload, dict):
        result["analysis"] = payload.get("analysis", {})
        for k in ("status", "status_reason", "artifacts"):
            if k in payload and payload[k] is not None:
                result[k] = payload[k]
        result.setdefault("run_meta", {})["analyze_exit_code"] = r.returncode
        _write_result(args.out, result)
    print(json.dumps({"status": "analyzed", "exit_code": r.returncode,
                      "result": os.path.join(args.out, "result.json")},
                     ensure_ascii=False, indent=2))
    return 0 if r.returncode == 0 else 2


def cmd_finalize(args):
    result_path = os.path.join(args.out, "result.json")
    r = subprocess.run(
        [sys.executable, os.path.join(SKILL_DIR, "scripts", "check_result_contract.py"),
         "--case", args.case, "--result", result_path, "--check-files"],
        capture_output=True, text=True, errors="replace")
    contract_report = r.stdout.strip()
    result = load_json(result_path) or {}
    coverage = result.setdefault("contract_coverage", {})
    if contract_report:
        try:
            coverage["check"] = json.loads(contract_report)
        except Exception:  # noqa: BLE001
            coverage["check"] = {"raw": contract_report}
    result.setdefault("run_meta", {})["finalize_exit_code"] = r.returncode
    _write_result(args.out, result)
    print(contract_report)
    return 0  # finalize itself does not hard-fail


def _set_status(out, status, reason):
    result = load_json(os.path.join(out, "result.json")) or {}
    result["status"] = status
    result["status_reason"] = reason
    _write_result(out, result)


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
    for name in ("start", "analyze", "finalize"):
        sp = sub.add_parser(name)
        sp.add_argument("--case", default="/input/case.json")
        sp.add_argument("--task", default="/input/task.md")
        sp.add_argument("--root", default="/input")
        sp.add_argument("--work", default="/app/work")
        sp.add_argument("--out", default="/app/output")
        if name == "analyze":
            sp.add_argument("--table")
            sp.add_argument("--group")
            sp.add_argument("--target")
            sp.add_argument("--drop-missing", action="store_true")
            sp.add_argument("--drop-outliers", action="store_true")
            sp.add_argument("--corr", choices=["pearson", "spearman"])
    args = ap.parse_args()
    if args.cmd == "start":
        return cmd_start(args)
    if args.cmd == "analyze":
        return cmd_analyze(args)
    return cmd_finalize(args)


if __name__ == "__main__":
    sys.exit(main())
