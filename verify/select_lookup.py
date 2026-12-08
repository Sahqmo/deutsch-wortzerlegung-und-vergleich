"""사전 조회(6단계)의 설정을 dev 낱말에서만 고른다. test 는 읽지 않는다.

조회 둘 (verify/wikt.py — 독일어판 Wiktionary 의 어원란과 음절 나눔):
  loan      어원란이 차용어라고 적은 낱말은 '합성어 아님'. 좁게(strict: entlehnt · Lehnwort …) 또는 넓게(+ from: von lateinisch … 처럼 다른 언어에서 왔다고만 적은 것)
  syllable  나눈 자리가 사전의 음절 경계가 아니면 그 분해를 버린다. block = 바로 '합성어 아님' | resplit = 음절 경계에서만 다시 나눠 보고, 그래도 없으면 '합성어 아님'

지금 덤프(pred_on.jsonl, 5단계 판정)의 낱말 가운데 '합성어 맞음'인 것에 조회를 걸어 본다. 합성어 사전에 통째로 있는 낱말은 조회하지 않는다(사전을 따른다).
사람 라벨 표본의 연습용 100줄(results/manual_sample_review.csv)에도 같은 후보를 견준다.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/select_lookup.py
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE), str(HERE.parent / "nlp")):
    if p not in sys.path:
        sys.path.insert(0, p)

import wikt  # noqa: E402
from rule import page_ok, syllable_fit, typo_reason  # noqa: E402
from scan import find_split  # noqa: E402

DATA, RESULTS = HERE / "data", HERE / "results"


def stage5(v: dict) -> bool:
    return bool(v["elements"]) and v["status"] == "compound" and page_ok(v) and not typo_reason(v)


def points(look: dict) -> frozenset[int]:
    out: set[int] = set()
    for syl in look["syll"]:
        pos = 0
        for s in syl[:-1]:
            pos += len(s)
            out.add(pos)
    return frozenset(out)


def decide(v: dict, look: dict | None, loan: str, syllable: str) -> tuple[bool, str]:
    """5단계에서 '합성어 맞음'인 낱말 v 가 이 후보에서도 맞음인가, 그리고 걸린 까닭."""
    if not look or v["in_lexicon"]:
        return True, ""
    if loan != "none" and (look["loan"] == "strict" or (loan == "broad" and look["loan"] == "from")):
        return False, "loan"
    if syllable != "none" and look["syll"] and not syllable_fit(v["elements"], v["word"], look["syll"]):
        if syllable == "resplit" and find_split(v["word"], v["word_zipf"], allowed=points(look)):
            return True, "resplit"
        return False, "syllable"
    return True, ""


def metrics(tp: int, fn: int, fp: int, tn: int) -> str:
    den = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / den if den else 0.0
    return f"TP {tp:5d} FN {fn:4d} FP {fp:4d} TN {tn:5d}  정밀도 {tp / (tp + fp) * 100:5.1f}  재현율 {tp / (tp + fn) * 100:5.1f}  특이도 {tn / (tn + fp) * 100:5.1f}  MCC {mcc:.4f}"


def main() -> None:
    assert wikt.available(), "조회 표가 없다 (nlp/data/de.parquet)"
    items = {}
    for line in (DATA / "eval_items.jsonl").open(encoding="utf-8"):
        it = json.loads(line)
        items[it["id"]] = it
    rows = []
    for line in (DATA / "pred_on.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        it = items[r["id"]]
        if it["part"] == "dev" and not it["seen"]:
            v = r["verdict"]
            rows.append((it, v, stage5(v), wikt.lookup(v["word"])))
    n_cls = Counter(it["cls"] for it, *_ in rows)
    n_head = Counter(it["cls"] for it, _, _, look in rows if look)
    print(f"dev · 처음 보는 낱말 {len(rows)}개: {dict(n_cls)}  (그 가운데 Wiktionary 표제어·굴절형: {dict(n_head)})\n")

    cands = [("none", "none"), ("strict", "none"), ("broad", "none"), ("none", "block"), ("none", "resplit"), ("strict", "block"), ("strict", "resplit"), ("broad", "block"), ("broad", "resplit")]
    names = {"none": "없음", "strict": "좁게", "broad": "넓게", "block": "어긋나면 막음", "resplit": "음절 경계에서 다시 나눔"}
    detail = {}
    for loan, syl in cands:
        c, why = Counter(), []
        for it, v, ok, look in rows:
            new, reason = decide(v, look, loan, syl) if ok else (False, "")
            g = it["cls"] == "compound"
            c["TP" if g and new else "FN" if g else "FP" if new else "TN"] += 1
            if ok and reason:
                why.append((it["word"], it["cls"], reason, "+".join(e["text"] for e in v["elements"])))
        detail[(loan, syl)] = why
        moved = Counter((cls, reason) for _, cls, reason, _ in why)
        print(f"차용 {names[loan]:3s} · 음절 {names[syl]:14s} {metrics(c['TP'], c['FN'], c['FP'], c['TN'])}")
        if why:
            print("      거름: 합성어 아닌 낱말 %d · 없는 말 %d | 잘못 막음: 실제 합성어 %d | 다시 나눠 살림: %d" % (
                sum(n for (cls, rs), n in moved.items() if cls == "noncompound" and rs != "resplit"), sum(n for (cls, rs), n in moved.items() if cls == "pseudo" and rs != "resplit"),
                sum(n for (cls, rs), n in moved.items() if cls == "compound" and rs != "resplit"), sum(n for (_, rs), n in moved.items() if rs == "resplit")))
    print()
    for key in (("broad", "resplit"),):
        why = detail[key]
        print("후보 '차용 넓게 · 음절 경계에서 다시 나눔'이 바꾸는 낱말")
        for cls, label in (("noncompound", "거른 합성어 아닌 낱말"), ("compound", "잘못 막은 실제 합성어"), ("pseudo", "거른 없는 말")):
            print(f"  {label}:", [(w, rs, sp) for w, c, rs, sp in why if c == cls and rs != "resplit"])
        print("  다시 나눠 살린 낱말:", [(w, c, sp) for w, c, rs, sp in why if rs == "resplit"])

    # 사람 라벨 표본의 연습용 100줄
    key_rows = list(csv.reader((RESULTS / "manual_sample_key.csv").open(encoding="utf-8-sig", newline="")))[1:]
    labels = {r[0]: r[2].strip().lower() for r in list(csv.reader((RESULTS / "manual_sample_review.csv").open(encoding="utf-8-sig", newline="")))[1:]}
    fix = RESULTS / "manual_sample_corrections.csv"
    if fix.exists():
        for r in list(csv.reader(fix.open(encoding="utf-8-sig", newline="")))[1:]:
            labels[r[0]] = r[3].strip().lower()
    from verdict import judge  # noqa: PLC0415

    human = []
    for k in key_rows:
        if k[2] != "dev" or labels.get(k[0]) not in ("o", "x"):
            continue
        v = json.loads(json.dumps(judge(k[1]).to_dict()))
        human.append((k[1], labels[k[0]] == "o", v, stage5(v), wikt.lookup(v["word"])))
    print(f"\n사람 라벨 표본 · 연습용 {len(human)}줄")
    for loan, syl in cands:
        c, why = Counter(), []
        for word, g, v, ok, look in human:
            new, reason = decide(v, look, loan, syl) if ok else (False, "")
            c["TP" if g and new else "FN" if g else "FP" if new else "TN"] += 1
            if ok and reason:
                why.append((word, "o" if g else "x", reason))
        print(f"차용 {names[loan]:3s} · 음절 {names[syl]:14s} TP {c['TP']} FN {c['FN']} FP {c['FP']} TN {c['TN']}  바뀌는 낱말: {why}")


if __name__ == "__main__":
    main()
