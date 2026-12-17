"""Prepare a blind editorial comparison from two existing sets of answers."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import sys

from sources import read, required


def load(p):
    return json.loads(read(p).decode("utf-8-sig"))


def validate(cases, answers):
    ids = [case["id"] for case in cases]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("missing cases or duplicate IDs")
    if set(ids) != set(answers):
        raise ValueError("case IDs must exactly match answer keys")
    for case in cases:
        required(case, "id", "prompt", "criterion")
        required(answers, case["id"])


def blind(cases, x, y, out):
    validate(cases, x)
    validate(cases, y)
    key, scores = {}, {}
    sheet = ["# 盲读", "先读材料。独立写下判断和证据，再打开对应关系。"]
    for case in cases:
        k = case["id"]
        order = ["first", "second"]
        if secrets.randbelow(2):
            order.reverse()
        key[k] = dict(zip("AB", order))
        key[k]["hashes"] = {a: hashlib.sha256(b[k].encode()).hexdigest()
                            for a, b in (("first", x), ("second", y))}
        sheet += ["## " + k, case["prompt"]]
        for label, pos in zip("AB", order):
            answer = x[k] if pos == "first" else y[k]
            sheet.extend(["### " + label, answer])
        sheet.append("复核要点\n\n" + case["criterion"])
        scores[k] = {"choice": "", "why": ""}
    out.mkdir(exist_ok=False)
    # Plain text avoids interpreting HTML embedded in candidate answers.
    (out / "review.txt").write_text("\n\n".join(sheet), encoding="utf-8")
    for name, data in (("key", key), ("scores", scores)):
        (out / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def score(folder):
    key, scores = load(folder / "key.json"), load(folder / "scores.json")
    if set(key) != set(scores) or not scores:
        raise ValueError("incomplete score sheet")
    total = dict(first=0, second=0, tie=0, reject=0)
    for k, s in scores.items():
        required(s, "choice", "why")
        if s["choice"] not in ("A", "B", "tie", "reject"):
            raise ValueError("use A/B/tie/reject")
        total[key[k].get(s["choice"], s["choice"])] += 1
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    prepare = sub.add_parser("blind")
    for arg in ("cases", "first", "second", "folder"):
        prepare.add_argument(arg, type=Path)
    sub.add_parser("score").add_argument("folder", type=Path)
    args = p.parse_args()
    try:
        if args.cmd == "blind":
            blind(load(args.cases), load(args.first), load(args.second), args.folder)
        else:
            print(json.dumps(score(args.folder)))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        sys.exit(f"error: {e}")
