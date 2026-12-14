#!/usr/bin/env python3
"""Verify result.json against the case's output_contract.

Parses output_contract as dict of field-definitions, a list, or {"fields": [...]}.
Checks that case_id is present, every contract field has a non-empty value, and
that path-typed fields point to files that exist under --out.

Exit: 0 pass, 1 contract mismatch, 2 unable to determine contract.
"""
import argparse
import json
import os
import sys


def load(p):
    if not p or not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def contract_fields(contract):
    if contract is None:
        return None
    if isinstance(contract, dict):
        if "fields" in contract and isinstance(contract["fields"], list):
            return [f if isinstance(f, str) else f.get("name", str(f))
                    for f in contract["fields"]]
        return list(contract.keys())
    if isinstance(contract, list):
        return [f if isinstance(f, str) else f.get("name", str(f))
                for f in contract]
    return None


def value_present(v):
    if v is None:
        return False
    if isinstance(v, (list, dict)):
        return bool(v)
    if isinstance(v, str):
        return bool(v.strip())
    return True


def find_value(result, key):
    if key in result:
        return result[key], "top"
    for sub in ("contract_answers", "answers", "fields", "data", "artifacts"):
        if isinstance(result.get(sub), dict) and key in result[sub]:
            return result[sub][key], sub
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    case = load(args.case)
    result = load(args.result)
    if result is None:
        print(json.dumps({"status": "result_missing", "path": args.result}))
        return 1

    contract = None
    if isinstance(case, dict):
        contract = case.get("output_contract", case.get("outputs"))
    fields = contract_fields(contract)
    if fields is None:
        print(json.dumps({"status": "contract_unknown",
                          "note": "no parseable output_contract in case"}))
        return 2

    missing, present, file_issues = [], {}, []
    for f in fields:
        v, loc = find_value(result, f)
        if not value_present(v):
            missing.append(f)
            continue
        present[f] = {"value": v, "loc": loc}
        # path-typed fields must point to a real file under --out
        field_def = contract.get(f) if isinstance(contract, dict) else None
        if isinstance(field_def, dict) and field_def.get("type") == "path":
            p = os.path.join(args.out, str(v))
            if not os.path.exists(p):
                file_issues.append(str(v))

    case_id = None
    if isinstance(result, dict):
        case_id = result.get("case_id")
    if not case_id:
        missing.append("case_id")

    status = "pass" if (not missing and not file_issues) else "fail"
    report = {
        "status": status,
        "case_id": case_id,
        "contract_fields": fields,
        "missing": missing,
        "file_issues": file_issues,
        "coverage": {"present": len(present), "total": len(fields)},
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
