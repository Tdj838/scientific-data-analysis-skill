#!/usr/bin/env python3
"""check_result_contract.py --case case.json --result result.json --out outdir

Verify that result.json contains the case_id and every output_contract field, and
that path-typed contract fields point to files that actually exist under --out.
Exit 0 on pass, 1 on failure.
"""
import argparse
import json
import os
import sys


def load_json(p):
    if not p or not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def contract_fields(contract):
    if isinstance(contract, dict):
        return list(contract.keys())
    if isinstance(contract, list):
        out = []
        for x in contract:
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict):
                out.append(x.get("name") or x.get("field") or str(x))
        return out
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    case = load_json(args.case) or {}
    result = load_json(args.result) or {}
    contract = case.get("output_contract") or case.get("outputs") or {}

    problems = []
    case_id = case.get("case_id") or case.get("id")
    if case_id is not None and result.get("case_id") != case_id:
        problems.append("case_id mismatch: expected %r got %r" % (case_id, result.get("case_id")))

    fields = contract_fields(contract)
    if not fields:
        # no explicit contract: require the standard fields at least
        for k in ("figure", "preflight"):
            if k not in result:
                problems.append("missing standard field %r" % k)

    for k in fields:
        v = result.get(k, result.get("contract_answers", {}).get(k))
        if v is None:
            problems.append("missing contract field %r" % k)
            continue
        # path-typed fields must exist under --out
        spec = contract.get(k) if isinstance(contract, dict) else None
        is_path = False
        if isinstance(spec, dict):
            is_path = spec.get("type") == "path" or spec.get("kind") == "path"
        elif k.lower() in ("figure", "preflight", "image", "artwork", "report", "file"):
            is_path = True
        if is_path:
            p = os.path.join(args.out, str(v))
            if not os.path.exists(p):
                problems.append("contract file missing: %s" % p)

    if problems:
        print(json.dumps({"status": "fail", "problems": problems}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "pass", "case_id": result.get("case_id"),
                      "fields_checked": fields}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
