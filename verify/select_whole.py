"""낱말 전체 검사(rule.whole_ok)의 조건과 문턱값을 dev 에서 고른다 — 2단계 (2026-12-06). test 묶음은 읽지 않는다.

요소 검사(rule.split_ok)를 통과한 분해 가운데 어떤 것을 더 막으면 행렬 B(입력한 낱말이 정말 합성어인가)의 MCC 가 가장 높은가를 본다.
범위는 주 지표와 같다: 시스템의 합성어 사전에 없는 입력(unseen).

후보 (조건을 조합한다. 하나라도 걸리면 '합성어 맞음'을 주지 않는다):
  scope   stats = 글자 통계로 경계를 찾은 분해에만 / all = 모든 분해에
  short   글자 수 ≤ len_short 인 요소가 다른 합성어 k_short 개 미만에서만 구성요소로 쓰였다
  name    이름(고유명사) 근거뿐인 요소: head = 핵어가 그렇다 / short = 핵어이거나 4글자 이하 / any = 어느 요소든   ← 채택하지 않았다 (rule.py 에 없다)
  whole   z = 낱말의 빈도 지수 ≥ t / kkmin = 낱말 − 가장 드문 요소 ≥ t / kkmean = 낱말 − 요소 평균 ≥ t   ← rule.py 에는 kkmean 만 있다
          WITH_FREQUENCY = False 이면 후보에서 뺀다 (지금). 처음 고를 때는 켜 두었고 kkmean ≥ 0.0 이 뽑혔다. 흔한 실제 합성어를 막아서 사용자 지적으로 뺐다 (결과.md 4절).

고르는 법: MCC 가 가장 높은 후보에서 TOLERANCE 안쪽인 후보들은 구별하지 않는다(교차검증에서 겹마다 다른 후보가 뽑힐 만큼 차이가 작다).
그 가운데 실제 합성어를 가장 적게 막는 것(TP 가 가장 큰 것)을, 그래도 같으면 MCC 가 높은 것을 고른다.
같은 절차를 5겹 교차검증(핵어 기준)으로 돌려, 고르는 절차 전체가 낙관적인 정도를 잰다.

여기서는 시스템 자원을 읽지 않는다: 예측 덤프(data/pred_on.jsonl)의 요소 특징에 rule.py 를 다시 적용한다.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/select_whole.py
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from rule import DEFAULT, split_ok, whole_ok  # noqa: E402

DATA = HERE / "data"
TOLERANCE = 0.002
FOLDS = 5
SHORT = [(3, 0), (3, 1), (3, 2), (3, 3), (3, 5), (4, 1), (4, 3)]  # (len_short, k_short). k_short 0 = 쓰지 않음
NAME = ["off", "head", "short", "any"]
WITH_FREQUENCY = False  # 낱말의 흔함을 보는 후보를 넣을지. 넣으면 후보 616가지, 빼면 56가지
WHOLE = [None] + ([("z", 3.0), ("z", 3.5), ("z", 4.0), ("kkmin", -0.5), ("kkmin", 0.0), ("kkmin", 0.5), ("kkmean", -1.0), ("kkmean", -0.5), ("kkmean", 0.0), ("kkmean", 0.5)] if WITH_FREQUENCY else [])


def candidates() -> list[dict]:
    return [{"scope": s, "len_short": n, "k_short": k, "name": nm, "whole": w} for s in ("stats", "all") for n, k in SHORT for nm in NAME for w in WHOLE]


def label(c: dict) -> str:
    short = f"짧은 요소(≤{c['len_short']}자) 생산성<{c['k_short']}" if c["k_short"] else "–"
    whole = "–" if c["whole"] is None else {"z": "낱말 빈도", "kkmin": "낱말−가장 드문 요소", "kkmean": "낱말−요소 평균"}[c["whole"][0]] + f" ≥ {c['whole'][1]}"
    return f"{'글자 통계 길만' if c['scope'] == 'stats' else '모든 분해'} | {short} | 이름: {c['name']} | {whole}"


def blocked(r: dict, c: dict) -> bool:
    """요소 검사를 통과한 분해 r 을 후보 c 가 막는가."""
    if c["scope"] == "stats" and r["route"] != "stats":
        return False
    els, wz = r["els"], r["wz"]
    if c["k_short"] and any(e["n"] <= c["len_short"] and e["prod"] < c["k_short"] for e in els):
        return True
    if c["name"] == "head" and els[-1]["why"] == "name":
        return True
    if c["name"] == "any" and any(e["why"] == "name" for e in els):
        return True
    if c["name"] == "short" and (els[-1]["why"] == "name" or any(e["why"] == "name" and e["n"] <= 4 for e in els)):
        return True
    if c["whole"] is not None and wz > 0:
        kind, t = c["whole"]
        ref = 0.0 if kind == "z" else min(e["z"] for e in els) if kind == "kkmin" else sum(e["z"] for e in els) / len(els)
        if wz - ref >= t:
            return True
    return False


def conf(rows: list[dict], c: dict | None) -> dict:
    tp = fp = fn = tn = 0
    for r in rows:
        yes = r["base"] and (c is None or not blocked(r, c))
        if yes and r["pos"]:
            tp += 1
        elif yes:
            fp += 1
        elif r["pos"]:
            fn += 1
        else:
            tn += 1
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, **rates(tp, fp, fn, tn)}


def rates(tp: int, fp: int, fn: int, tn: int) -> dict:
    den = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return {"precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn), "mcc": (tp * tn - fp * fn) / den if den else 0.0}


def pick(rows: list[dict], cands: list[dict]) -> tuple[dict, list[tuple[dict, dict]]]:
    """(고른 후보, MCC 순으로 늘어놓은 (지표, 후보))"""
    scored = sorted(((conf(rows, c), c) for c in cands), key=lambda x: -x[0]["mcc"])
    near = [x for x in scored if x[0]["mcc"] >= scored[0][0]["mcc"] - TOLERANCE]
    return max(near, key=lambda x: (x[0]["tp"], x[0]["mcc"]))[1], scored


def load_dev() -> list[dict]:
    """dev · unseen 항목 → 고르는 데 필요한 것만."""
    items = {}
    with (DATA / "eval_items.jsonl").open(encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            if it["part"] == "dev" and not it["seen"]:
                items[it["id"]] = it
    rows = []
    with (DATA / "pred_on.jsonl").open(encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            it = items.get(rec["id"])
            if it is None:
                continue
            v = rec["verdict"]
            assert "route" in v, "예측 덤프가 2단계 이전 것이다: predict.py 를 다시 돌릴 것"
            rows.append({"word": v["word"], "pos": it["cls"] == "compound", "head": it["head"], "wz": v["word_zipf"], "route": v["route"], "els": v["elements"],
                         "base": v["status"] == "compound" and split_ok(v["elements"])})
    assert len(rows) == len(items), "pred_on.jsonl 에 빠진 항목이 있다"
    return rows


def show(c: dict) -> str:
    return f"TP {c['tp']} FP {c['fp']} FN {c['fn']} TN {c['tn']} | 정밀도 {c['precision']:.3f} 재현율 {c['recall']:.3f} MCC {c['mcc']:.4f}"


def split_text(r: dict) -> str:
    return " + ".join(e["text"] for e in r["els"])


def report(rows: list[dict]) -> dict:
    cands = candidates()
    base = conf(rows, None)
    best, scored = pick(rows, cands)
    near = [x for x in scored if x[0]["mcc"] >= scored[0][0]["mcc"] - TOLERANCE]
    print(f"dev · 합성어 사전에 없는 입력 {len(rows)}개 · 후보 {len(cands)}가지\n")
    print(f"낱말 전체 검사 없이 (요소 검사만): {show(base)}\n")
    print("MCC 가 높은 15가지")
    for c, cand in scored[:15]:
        print(f"  {show(c)} | {label(cand)}")
    print("\n조건을 하나씩만 켠 것 (글자 통계 길만, 짧은 요소는 3자 이하)")
    for cand in cands:
        if cand["scope"] == "stats" and cand["len_short"] == 3 and (cand["k_short"] > 0) + (cand["name"] != "off") + (cand["whole"] is not None) == 1:
            c = conf(rows, cand)
            print(f"  막은 실제 합성어 {base['tp'] - c['tp']:3d} · 거른 비합성어 {base['fp'] - c['fp']:3d} | MCC {c['mcc']:.4f} | {label(cand)}")
    print(f"\n최고 MCC {scored[0][0]['mcc']:.4f} 에서 {TOLERANCE} 안쪽인 후보 {len(near)}가지 가운데 실제 합성어를 가장 적게 막는 것:")
    print(f"  → {label(best)}\n     {show(conf(rows, best))}")

    # 고르는 절차 전체를 교차검증: 4겹에서 고르고 남은 1겹에서 잰다
    fold = lambda r: int(hashlib.md5(("whole:" + r["head"]).encode()).hexdigest(), 16) % FOLDS  # noqa: E731
    held, held_base, picks = Counter(), Counter(), Counter()
    for k in range(FOLDS):
        train, test = [r for r in rows if fold(r) != k], [r for r in rows if fold(r) == k]
        chosen, _ = pick(train, cands)
        picks[label(chosen)] += 1
        for key in ("tp", "fp", "fn", "tn"):
            held[key] += conf(test, chosen)[key]
            held_base[key] += conf(test, None)[key]
    print(f"\n{FOLDS}겹 교차검증 (겹마다 따로 고른 뒤 남은 겹에서 잰 것을 합침)")
    print(f"  요소 검사만:        MCC {rates(**held_base)['mcc']:.4f}  TP {held_base['tp']} FP {held_base['fp']}")
    print(f"  겹마다 고른 후보로: MCC {rates(**held)['mcc']:.4f}  TP {held['tp']} FP {held['fp']}")
    for name, n in picks.most_common():
        print(f"    {n}겹에서 고름: {name}")

    # 고른 후보가 rule.py 에 적어 둔 값과 같은가, rule.whole_ok 가 같은 결과를 내는가
    expressible = best["scope"] == "stats" and best["name"] == "off" and (best["whole"] is None or best["whole"][0] == "kkmean")
    mine = {"len_short": best["len_short"], "k_short": best["k_short"], "kk": best["whole"][1] if best["whole"] else None}
    same = expressible and all(DEFAULT[k] == v for k, v in mine.items())
    print(f"\nrule.py 의 값: len_short={DEFAULT['len_short']} k_short={DEFAULT['k_short']} kk={DEFAULT['kk']}")
    print(f"→ {'같다' if same else '다르다: rule.py 를 고치고 predict.py 를 다시 돌릴 것'}")
    if same:
        assert all(blocked(r, best) == (not whole_ok(r["els"], r["wz"], r["route"])[0]) for r in rows if r["base"]), "이 파일의 계산과 rule.whole_ok 가 다르다"
        lost = sorted((r for r in rows if r["base"] and r["pos"] and blocked(r, best)), key=lambda r: r["word"])
        cut = sorted((r for r in rows if r["base"] and not r["pos"] and blocked(r, best)), key=lambda r: r["word"])
        kept = sorted((r for r in rows if r["base"] and not r["pos"] and not blocked(r, best)), key=lambda r: r["word"])
        why = lambda r: whole_ok(r["els"], r["wz"], r["route"])[1]  # noqa: E731
        print(f"\n막힌 실제 합성어 {len(lost)}개: " + "; ".join(f"{r['word']} → {split_text(r)} <{why(r)}>" for r in lost))
        print(f"\n걸러진 비합성어 {len(cut)}개: " + "; ".join(f"{r['word']} → {split_text(r)} <{why(r)}>" for r in cut))
        print(f"\n여전히 통과하는 비합성어 {len(kept)}개: " + "; ".join(f"{r['word']} → {split_text(r)} [{r['route']}]" for r in kept))
    return {"base": base, "best": best, "picked": conf(rows, best), "same": same, "cv": {"base": dict(held_base), "picked": dict(held)}}


if __name__ == "__main__":
    report(load_dev())
