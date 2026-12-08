"""철자 검사(5단계)의 설정을 dev 낱말에서 고른다 → 표를 찍는다 (verify/결과.md 17절).

기준(사용자, 2026-12-08): 낱말이 말뭉치에 없는데 글자 하나만 다른 낱말이 말뭉치에 있으면 오타로 보고 '합성어 맞음'을 주지 않는다.
여기서 정하는 것: ① 이웃 낱말의 빈도 지수 문턱(typo_z)과 끝 글자 편집으로 닿는 이웃을 넣을 것인가 ② 어느 길로 나온 분해에 적용할 것인가
③ 끝 글자 이웃 가운데 어미만 다른 꼴(굴절형)이 아닌 것은 오타로 볼 것인가(typo_tail).

4단계까지의 판정(rule.page_ok)이 '합성어 맞음'이라 한 dev 낱말(처음 보는 낱말)에 후보를 하나씩 걸어 보고, 행렬 B(낱말이 정말 합성어인가)의 지표를 견준다.
①②의 이웃은 예측 덤프에 든 값이 아니라 여기서 다시 찾는다(typo.neighbors) — 끝 글자의 정의를 바꿔 보려면 이웃이 모두 필요하다.
③과 'rule.py 의 값'은 덤프에 든 이웃(near — 끝 글자 이웃이 굴절형인지는 형태 분석기가 판정할 때 본 것)과 rule.py 의 함수를 그대로 쓴다.

참고로 '조각 대조'(분석기만 아는 조각인데 말뭉치에는 없는 조각이 있으면 통과시키지 않는다)가 철자 검사 뒤에도 더 얻는 것이 있는지도 같이 잰다.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/select_typo.py
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (str(HERE), str(HERE.parent / "nlp")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from rule import DEFAULT, near_hint, page_ok, typo_neighbor  # noqa: E402
from typo import neighbors  # noqa: E402

DATA = HERE / "data"
Z_GRID = (1.0, 1.5, 2.0, 2.5, 3.0)
EXCLUDE = {"끝 글자 붙이기·빼기 제외": ("tail",), "끝 글자 바꾸기까지 제외": ("tail", "last"), "모두 포함": ()}
ROUTE_SETS = {"모든 길": ("analyzer", "stats", "scan"), "글자 통계 + 나눌 자리 찾기": ("stats", "scan"), "나눌 자리 찾기만": ("scan",)}
KO = {"compound": "실제 합성어", "noncompound": "합성어 아닌 낱말", "pseudo": "없는 말"}


def metrics(tp: int, fp: int, fn: int, tn: int) -> dict:
    den = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return {"prec": tp / (tp + fp), "rec": tp / (tp + fn), "spec": tn / (tn + fp), "mcc": (tp * tn - fp * fn) / den}


def load() -> list[dict]:
    items = {}
    for line in (DATA / "eval_items.jsonl").open(encoding="utf-8"):
        it = json.loads(line)
        if it["part"] == "dev" and not it["seen"]:
            items[it["id"]] = it
    rows = []
    for line in (DATA / "pred_on.jsonl").open(encoding="utf-8"):
        rec = json.loads(line)
        it = items.get(rec["id"])
        if it is None:
            continue
        v = rec["verdict"]
        ok = v["status"] == "compound" and page_ok(v)  # 4단계까지의 판정 (철자 검사 넣기 전)
        nbs = neighbors(v["word"]) if ok and v["word_zipf"] == 0 and not v["in_lexicon"] else []
        rows.append({"word": it["word"], "cls": it["cls"], "v": v, "ok": ok, "nbs": nbs})
    return rows


def flagged(r: dict, zmin: float, exclude: tuple[str, ...], routes: tuple[str, ...]) -> dict | None:
    """이 후보에서 오타로 걸리는가 → 걸리게 한 이웃 (없으면 None)."""
    if r["v"]["route"] not in routes:
        return None
    return next((nb for nb in r["nbs"] if nb["z"] >= zmin and nb["where"] not in exclude), None)


def score(rows: list[dict], keep) -> dict:  # noqa: ANN001
    c = Counter()
    for r in rows:
        pos = r["ok"] and keep(r)
        c[("T" if pos == (r["cls"] == "compound") else "F") + ("P" if pos else "N")] += 1
    return {"tp": c["TP"], "fp": c["FP"], "fn": c["FN"], "tn": c["TN"], **metrics(c["TP"], c["FP"], c["FN"], c["TN"])}


def line(name: str, s: dict, base: dict | None = None, cut: Counter | None = None) -> str:
    d = f" | {s['mcc'] - base['mcc']:+.4f}" if base else " | –"
    c = f" | {cut['compound']} | {cut['noncompound']} | {cut['pseudo']}" if cut is not None else " | – | – | –"
    return f"| {name}{c} | {s['tp']} | {s['fp']} | {100 * s['prec']:.1f}% | {100 * s['rec']:.1f}% | {100 * s['spec']:.1f}% | {s['mcc']:.4f}{d} |"


HEAD = "| 후보 | 걸리는 실제 합성어 | 걸리는 합성어 아닌 낱말 | 걸리는 없는 말 | TP | FP | 정밀도 | 재현율 | 특이도 | MCC | MCC 차이 |\n|---|---|---|---|---|---|---|---|---|---|---|"


def main() -> None:
    rows = load()
    base = score(rows, lambda r: True)
    passed = [r for r in rows if r["ok"]]
    no_corpus = [r for r in passed if r["v"]["word_zipf"] == 0 and not r["v"]["in_lexicon"]]
    print(f"dev · 처음 보는 낱말 {len(rows)}개. 4단계 판정이 '합성어 맞음'이라 한 낱말 {len(passed)}개, 그중 말뭉치에 없는 낱말 {len(no_corpus)}개 "
          f"({', '.join(f'{KO[k]} {n}' for k, n in Counter(r['cls'] for r in no_corpus).most_common())})\n")
    by_route = Counter((r["v"]["route"], r["cls"]) for r in no_corpus)
    print("말뭉치에 없는 '합성어 맞음' — 분해가 나온 길별:")
    for route in ("analyzer", "stats", "scan"):
        print(f"  {route:9s} " + " · ".join(f"{KO[c]} {by_route[(route, c)]}" for c in KO))

    print("\n## ① 문턱 × 끝 글자 (모든 길에 적용)\n")
    print(HEAD)
    print(line("철자 검사 없음 (4단계 판정)", base))
    for ex_name, ex in EXCLUDE.items():
        for z in Z_GRID:
            cut = Counter(r["cls"] for r in passed if flagged(r, z, ex, ROUTE_SETS["모든 길"]))
            s = score(rows, lambda r, z=z, ex=ex: not flagged(r, z, ex, ROUTE_SETS["모든 길"]))
            print(line(f"이웃 빈도 ≥ {z} · {ex_name}", s, base, cut))

    print("\n## ② 적용할 길 (끝 글자 붙이기·빼기 제외)\n")
    print(HEAD)
    for rt_name, rt in ROUTE_SETS.items():
        for z in Z_GRID:
            cut = Counter(r["cls"] for r in passed if flagged(r, z, ("tail",), rt))
            s = score(rows, lambda r, z=z, rt=rt: not flagged(r, z, ("tail",), rt))
            print(line(f"{rt_name} · 이웃 빈도 ≥ {z}", s, base, cut))

    assert all("near" in r["v"] for r in rows), "덤프에 이웃(near)이 없다: predict.py 를 다시 돌릴 것"
    print("\n## ③ 끝 글자 이웃: 어미만 다른 꼴(굴절형)이 아닌 것도 오타로 보면 (덤프의 near · rule.typo_neighbor)\n")
    tails = [r for r in passed if (r["v"].get("near") or {}).get("tail") and not r["v"]["word_zipf"] and not r["v"]["in_lexicon"]]
    infl = Counter((r["v"]["route"], r["cls"], r["v"]["near"]["tail"]["infl"]) for r in tails)
    print("끝 글자 이웃이 있는 '합성어 맞음' · 말뭉치에 없는 낱말 — 길 · 부류 · 굴절형인가:")
    for route in ("analyzer", "stats", "scan"):
        print(f"  {route:9s} " + " · ".join(f"{KO[c]}: 굴절형 {infl[(route, c, True)]} / 아님 {infl[(route, c, False)]}" for c in KO))
    print()
    print(HEAD)
    for rt_name, rt in ROUTE_SETS.items():
        for z in (1.0, 1.5, 2.0):
            for tail in (False, True):
                hit = lambda r, z=z, rt=rt, tail=tail: typo_neighbor(r["v"], typo_z=z, typo_routes=list(rt), typo_tail=tail)  # noqa: E731
                cut = Counter(r["cls"] for r in passed if hit(r))
                print(line(f"{rt_name} · 이웃 빈도 ≥ {z} · 끝 글자 이웃 {'(굴절형 아닌 것) 포함' if tail else '제외'}", score(rows, lambda r, hit=hit: not hit(r)), base, cut))

    chosen = lambda r: not typo_neighbor(r["v"])  # noqa: E731 — rule.py 의 값
    after = score(rows, chosen)
    print(f"\n## rule.py 의 값: typo_z = {DEFAULT['typo_z']} · 길 = {tuple(DEFAULT['typo_routes'])} · 굴절형이 아닌 끝 글자 이웃 포함 = {DEFAULT['typo_tail']}\n")
    print(HEAD)
    print(line("철자 검사 없음 (4단계 판정)", base))
    print(line("철자 검사 (rule.py 의 값)", after, base, Counter(r["cls"] for r in passed if not chosen(r))))
    for cls in ("compound", "noncompound", "pseudo"):
        hit = [(r["word"], typo_neighbor(r["v"])) for r in passed if r["cls"] == cls and not chosen(r)]
        print(f"\n걸리는 {KO[cls]} {len(hit)}개: " + ", ".join(f"{w} ↔ {nb['form']}({nb['z']}{', 끝 글자' if nb['tail'] else ''})" for w, nb in hit[:40]))
    left = [r for r in passed if r["cls"] == "pseudo" and chosen(r)]
    print(f"\n철자 검사를 넣고도 '합성어 맞음'인 없는 말 {len(left)}개: " + ", ".join(f"{r['word']}({r['v']['route']})" for r in left[:40]))
    hinted = [r for r in passed if chosen(r) and near_hint({**r["v"], "route": ""})]
    print(f"\n판정은 '합성어 맞음' 그대로이고 화면에 안내만 붙는 낱말(이웃 빈도 ≥ {DEFAULT['hint_z']}, 굴절형인 끝 글자 이웃 제외): "
          + " · ".join(f"{KO[c]} {n}" for c, n in ((c, sum(r['cls'] == c for r in hinted)) for c in KO)))

    # ── 참고: 조각 대조 (철자 검사 뒤에도 더 얻는 것이 있는가) ──
    weak = lambda r: any(e["why"] == "analyzer" and e["z"] == 0 for e in r["v"]["elements"])  # noqa: E731 — 분석기만 아는 조각인데 말뭉치에는 없다
    print("\n## 참고: 조각 대조 — 분석기만 아는 조각인데 말뭉치에 없는 조각이 있으면 통과시키지 않는다 (나눌 자리 찾기로 나온 분해만, 뒤에서 막는 방식)\n")
    print(HEAD)
    print(line("철자 검사만", after, base))
    for name, keep in (("조각 대조만", lambda r: not (r["v"]["route"] == "scan" and weak(r))),
                       ("철자 검사 + 조각 대조", lambda r: chosen(r) and not (r["v"]["route"] == "scan" and weak(r)))):
        cut = Counter(r["cls"] for r in passed if not keep(r))
        print(line(name, score(rows, keep), base, cut))
    more = [r for r in passed if chosen(r) and r["v"]["route"] == "scan" and weak(r)]
    print(f"\n철자 검사를 통과한 낱말 중 조각 대조가 더 막는 것 {len(more)}개: " + " · ".join(f"{KO[c]} {n}" for c, n in Counter(r["cls"] for r in more).most_common()))
    for cls in ("compound", "noncompound", "pseudo"):
        print(f"  {KO[cls]}: " + ", ".join(f"{r['word']} → {' + '.join(e['text'] for e in r['v']['elements'])}" for r in more if r["cls"] == cls)[:1500])


if __name__ == "__main__":
    main()
