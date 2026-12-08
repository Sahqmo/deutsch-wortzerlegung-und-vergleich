"""사람이 o / x / ? 로 라벨링한 표본(results/manual_sample_review.csv)으로 판정을 채점한다 → results/manual_eval.md

정답은 사람의 라벨뿐이다(Wiktionary 구분은 층 이름으로만 쓴다). '?'와 빈칸은 채점에서 뺀다.
사용자의 원본 라벨 파일(manual_sample_review.csv)은 고치지 않는다. 사용자가 나중에 정한 수정은 manual_sample_corrections.csv 에 적고 여기서 겹쳐 쓴다.
판정은 verdict.judge 를 지금 규칙으로 직접 돌려서 얻는다(사람 라벨은 시스템 자원에서 나온 것이 아니라서 독립 규칙을 어기지 않는다).
시험용(test, 뒤 300줄)은 규칙을 확정한 뒤 한 번만 쓰는 묶음이다. 규칙을 고쳤다면 이 파일의 시험용 수치를 다시 내지 않는다.

표본은 합성어 · 파생어 · 단순어 층에서 같은 비율(약 35 · 33 · 33%)로 뽑았다. 실제 입력의 비율이 아니므로 두 가지로 낸다:
  ① 표본 그대로 (정밀도는 표본의 합성어 비율에 끌려간다)
  ② 층의 모집단 크기로 가중 (합성어 사전에 없는 Wiktionary 명사 22,251개 안에서의 추정치; 층별 모집단 크기는 표본을 뽑을 때 센 값)
실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/score_manual.py
"""

from __future__ import annotations

import csv
import datetime
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "nlp")):
    if p not in sys.path:
        sys.path.insert(0, p)

from calibrate import big_records, calibrate  # noqa: E402
from verdict import judge  # noqa: E402

POOL = {"compound": 869, "derivation": 7252, "simple": 14130}  # make_manual_sample.py 가 세어 준 층별 모집단 (2026-12-07)
STRATA = ("compound", "derivation", "simple")
CALL = {"ok": "맞음", "bad": "아님", "none": "확인 못함"}
# 화면(Verdict.tsx 의 CALL_OF_REASON)과 같은 판정 셋: yes = 합성어 맞음, no = 합성어 아님, unsure = 확인하지 못함
SCREEN = {"ok": "yes", "element": "no", "head": "no", "short": "no", "frequent": "no", "proper": "no", "prefix": "no", "suffix": "no", "simplex": "no", "derived": "no", "unknown": "unsure", "unverified": "unsure", "typo": "unsure", "loan": "no", "syllable": "no"}
SCREEN_KO = {"yes": "합성어 맞음", "no": "합성어 아님", "unsure": "확인하지 못함"}
NO_SPLIT = ("simplex", "derived", "unknown", "unverified")  # 판정이 none: 나눌 자리를 찾지 못했거나 확인하지 못함
OUT = HERE / "results"


def load(p: Path) -> list[list[str]]:
    return list(csv.reader(p.open(encoding="utf-8-sig", newline="")))[1:]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def weighted(rows: list[dict], rng: random.Random | None) -> dict[str, float]:
    """층 크기로 가중한 TP/FP/FN/TN 비율. rng 가 있으면 층 안에서 되뽑기."""
    by = defaultdict(list)
    for r in rows:
        by[r["stratum"]].append(r)
    cell = Counter()
    for s, group in by.items():
        g = [rng.choice(group) for _ in group] if rng else group
        for r in g:
            cell[(r["gold"], r["pos"])] += POOL[s] / len(g)
    tp, fp, fn, tn = cell[(True, True)], cell[(False, True)], cell[(True, False)], cell[(False, False)]
    return {"prec": tp / (tp + fp) if tp + fp else float("nan"), "rec": tp / (tp + fn), "spec": tn / (tn + fp), "n_pos": tp + fp, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def table(rows: list[dict], title: str, lines: list[str]) -> dict:
    tp = sum(r["gold"] and r["pos"] for r in rows)
    fp = sum(not r["gold"] and r["pos"] for r in rows)
    fn = sum(r["gold"] and not r["pos"] for r in rows)
    tn = sum(not r["gold"] and not r["pos"] for r in rows)
    lines += [f"### {title}", "", f"채점한 낱말 {len(rows)}개 (사람이 합성어라 한 것 {tp + fn}, 아니라 한 것 {fp + tn})", ""]
    lines += ["| | 판정: 합성어 맞음 | 판정: 합성어 아님 · 확인 못함 |", "|---|---|---|", f"| **사람: 합성어 (o)** | {tp} (TP) | {fn} (FN) |", f"| **사람: 합성어 아님 (x)** | {fp} (FP) | {tn} (TN) |", ""]
    three = Counter((r["gold"], r["screen"]) for r in rows)
    lines += ["같은 표를 판정 세 가지로 풀면:", "", "| | 맞음 | 아님 | 확인 못함 |", "|---|---|---|---|"]
    for g, name in ((True, "사람: 합성어"), (False, "사람: 합성어 아님")):
        lines.append(f"| {name} | {three[(g, 'yes')]} | {three[(g, 'no')]} | {three[(g, 'unsure')]} |")
    lo, hi = wilson(tp, tp + fp); lines += ["", f"- 정밀도(‘맞음’ 중 사람도 합성어) {pct(tp / (tp + fp)) if tp + fp else '—'} (95% 구간 {pct(lo)} ~ {pct(hi)}, 표본의 합성어 비율에 따라 달라지는 값)"]
    lo, hi = wilson(tp, tp + fn); lines += [f"- 재현율(사람이 합성어라 한 것 중 ‘맞음’) {pct(tp / (tp + fn))} ({pct(lo)} ~ {pct(hi)})"]
    lo, hi = wilson(tn, tn + fp); lines += [f"- 특이도(사람이 합성어 아님이라 한 것 중 걸러 낸 것) {pct(tn / (tn + fp))} ({pct(lo)} ~ {pct(hi)})", ""]
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def interval(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"value": (k / n if n else None), "lo": lo, "hi": hi, "k": k, "n": n}


def to_json(rows: list[dict], fixes: dict, skipped: Counter) -> dict:
    """화면(src/lib/verify-schema.ts 의 ManualSchema)이 읽는 요약. 시험용이 주 결과, 연습용은 참고."""
    out: dict = {
        "generated": datetime.date.today().isoformat(),
        "corrections": [{"word": w, "from": o or "빈칸", "to": n} for w, o, n in fixes.values()],
        "skipped": {f"{part}:{lab}": n for (part, lab), n in skipped.items()},
    }
    for part in ("test", "dev"):
        sub = [r for r in rows if r["part"] == part]
        tp = sum(r["gold"] and r["pos"] for r in sub)
        fp = sum(not r["gold"] and r["pos"] for r in sub)
        fn = sum(r["gold"] and not r["pos"] for r in sub)
        tn = sum(not r["gold"] and not r["pos"] for r in sub)
        calls = {g: {c: sum(1 for r in sub if r["gold"] == (g == "o") and r["screen"] == c) for c in ("yes", "no", "unsure")} for g in ("o", "x")}
        strata = []
        for st in STRATA:
            g = [r for r in sub if r["stratum"] == st]
            o = [r for r in g if r["gold"]]
            strata.append({"name": st, "n": len(g), "o": len(o), "o_ok": sum(r["pos"] for r in o), "x": len(g) - len(o), "x_ok": sum(r["pos"] for r in g if not r["gold"])})
        d = {"n": len(sub), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": interval(tp, tp + fp), "recall": interval(tp, tp + fn), "specificity": interval(tn, tn + fp), "calls": calls, "strata": strata}
        if part == "test":
            rng = random.Random(7)
            est = weighted(sub, None)
            boots = [weighted(sub, rng) for _ in range(2000)]
            d["weighted"] = {k: {"value": est[k], "lo": sorted(b[k] for b in boots)[50], "hi": sorted(b[k] for b in boots)[1949]} for k in ("prec", "rec", "spec")}
            d["examples"] = {
                "fp": [{"word": r["word"], "split": r["els"], "stratum": r["stratum"]} for r in sub if not r["gold"] and r["pos"]],
                "fn": [{"word": r["word"], "call": r["call"], "reason": r["reason"], "split": r["els"]} for r in sub if r["gold"] and not r["pos"]],
            }
            reasons: Counter = Counter((r["call"], r["reason"]) for r in sub if r["gold"] and not r["pos"])
            d["fn_reasons"] = [{"call": c, "reason": rs, "n": n} for (c, rs), n in reasons.most_common()]
        out[part] = d
    # 다리: 사람 라벨과 자동 정답(평가 낱말 목록)이 둘 다 있는 낱말에서 두 정답이 얼마나 같은가. 큰 자동 평가를 사람 라벨 옆에 놓고 읽는 근거다.
    auto_cls: dict[str, str] = {}
    for line in (HERE / "data/eval_items.jsonl").open(encoding="utf-8"):
        item = json.loads(line)
        auto_cls[item["word"]] = item["cls"]
    both = [r for r in rows if r["word"] in auto_cls]
    cells = Counter((auto_cls[r["word"]], r["gold"]) for r in both)
    out["bridge"] = {
        "n": len(both),
        "agree": sum(n for (c, g), n in cells.items() if (c == "compound") == g),
        "cells": {"compound_o": cells[("compound", True)], "compound_x": cells[("compound", False)], "noncompound_o": cells[("noncompound", True)], "noncompound_x": cells[("noncompound", False)]},
    }
    # 보정: 큰 자동 평가의 정답을 사람 라벨로 고쳐서 한 결과로 합친다 (verify/calibrate.py). 라벨이 모자라면 붙이지 않는다.
    # 사람 라벨은 낱말의 정답이므로, 자동 평가 목록에 있는 낱말의 정답을 고치는 데에는 모두 쓴다(연습용 · 시험용 · 두 번째 시트).
    # 다만 목록에 없던 낱말을 새로 더할 때는 시험용만 더한다 — 연습용(앞 100줄)은 규칙을 다듬을 때 본 낱말이라서다.
    # 화면에서 낱말 하나의 칸을 정할 때(gold_check.py)도 같은 규칙이다: 사람 라벨이 있으면 그것이 먼저.
    human = {r["word"]: r["gold"] for r in rows}
    n_sheet = 0
    sheet = HERE / "results/calibration_sample_review.csv"
    if sheet.exists():
        for r in load(sheet):
            if len(r) > 2 and r[2].strip().lower() in ("o", "x"):
                human[r[1]] = r[2].strip().lower() == "o"
                n_sheet += 1
    # 합침: 큰 자동 평가(시험용 · 처음 보는 낱말)의 낱말에 사람 라벨을 겹쳐 쓰고(두 목록에 모두 있는 낱말은 사람 라벨이 정답),
    # 자동 평가 목록에 없는 사람 라벨 낱말을 더해서 한 confusion matrix 로 센다.
    records = big_records()
    base_words = {r["word"] for r in records}
    pseudo = {"pos": 0, "neg": 0}
    words: list[dict] = []  # 합친 목록의 낱말마다: 정답 · 정답의 출처(human 사람 라벨 · auto 자동 정답 · pseudo 만든 없는 말) · 판정 · 칸
    overridden = flipped = 0
    for r in records:
        if r["cls"] == "pseudo":  # 일부러 만든 없는 말은 합성어가 아니다
            pseudo["pos" if r["pos"] else "neg"] += 1
            words.append({"word": r["word"], "gold": False, "src": "pseudo", "pos": r["pos"], "reason": r["reason"], "split": r["split"]})
            continue
        auto_gold = r["cls"] == "compound"
        gold = human.get(r["word"], auto_gold)
        if r["word"] in human:
            overridden += 1
            flipped += gold != auto_gold
        words.append({"word": r["word"], "gold": gold, "src": "human" if r["word"] in human else "auto", "pos": r["pos"], "reason": r["reason"], "split": r["split"]})
    n_auto = len(records)
    extra = [r for r in rows if r["part"] == "test" and r["word"] not in base_words]
    for r in extra:
        words.append({"word": r["word"], "gold": r["gold"], "src": "human", "pos": r["pos"], "reason": r["reason"], "split": r["els"]})
    for w in words:
        w["cell"] = ("TP" if w["pos"] else "FN") if w["gold"] else ("FP" if w["pos"] else "TN")
    by_cell = Counter(w["cell"] for w in words)
    tp, fn, fp, tn = by_cell["TP"], by_cell["FN"], by_cell["FP"], by_cell["TN"]
    real_tn, real_fp = tn - pseudo["neg"], fp - pseudo["pos"]  # 없는 말을 뺀 실제 낱말

    # 화면에서 낱말을 눌러 다시 점검할 수 있게: 칸별 낱말 (FP 와 ‘나눴지만 막은’ FN 은 전부, 나머지는 무작위로 일부)
    rng = random.Random(20261208)
    brief = lambda w: {"word": w["word"], "split": w["split"], "reason": w["reason"], "src": w["src"]}  # noqa: E731

    def listing(cell: str, limit: int | None, keep=lambda w: True) -> dict:  # noqa: ANN001
        pool = sorted((w for w in words if w["cell"] == cell and keep(w)), key=lambda w: w["word"].lower())
        shown = pool if limit is None or len(pool) <= limit else sorted(rng.sample(pool, limit), key=lambda w: w["word"].lower())
        return {"total": len(pool), "items": [brief(w) for w in shown]}

    blocked = lambda w: w["reason"] not in NO_SPLIT  # noqa: E731 — 분해는 나왔거나 이름·파생어로 먼저 정해서 ‘합성어 아님’이 된 것
    lists = {
        "fp": listing("FP", None),
        "fn_blocked": listing("FN", None, blocked),
        "fn_nosplit": listing("FN", 60, lambda w: not blocked(w)),
        "tp": listing("TP", 40),
        "tn": listing("TN", 40, lambda w: w["src"] != "pseudo"),  # 걸러 낸 없는 말(4천여 개)은 목록에서 뺀다
    }
    src_ko = {"human": "사람 라벨", "auto": "자동 정답", "pseudo": "만든 없는 말"}
    with (OUT / "pooled_cells.csv").open("w", encoding="utf-8-sig", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["낱말", "칸", "정답", "정답의 출처", "페이지의 판정", "판정의 까닭", "페이지의 분해"])
        for w in sorted(words, key=lambda w: (("FP", "FN", "TP", "TN").index(w["cell"]), w["word"].lower())):
            cw.writerow([w["word"], w["cell"], "합성어" if w["gold"] else "합성어 아님", src_ko[w["src"]], SCREEN_KO[SCREEN[w["reason"]]], w["reason"], w["split"]])
    out["pooled"] = {
        "n": tp + fp + fn + tn, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": interval(tp, tp + fp), "recall": interval(tp, tp + fn), "specificity": interval(tn, tn + fp),
        "specificity_real": interval(real_tn, real_tn + real_fp),
        "n_auto": n_auto, "n_pseudo": pseudo["pos"] + pseudo["neg"], "n_pseudo_fp": pseudo["pos"], "n_extra": len(extra), "n_overridden": overridden, "n_flipped": flipped, "n_sheet": n_sheet,
        "fn_reasons": [{"reason": k, "n": n} for k, n in Counter(w["reason"] for w in words if w["cell"] == "FN").most_common()],
        "words": lists,
    }
    cal = calibrate(human)
    if cal and cal.get("ready"):
        out["calibrated"] = cal
    elif cal:
        print("보정하지 못했다 — 칸별 사람 라벨 수 " + str(cal["labeled"]) + " · 필요 " + str(cal["need"]))
    return out


def main() -> None:
    lab = {r[0]: r[2].strip().lower() for r in load(HERE / "results/manual_sample_review.csv")}
    fixes = {r[0]: (r[1], r[2].strip().lower(), r[3].strip().lower()) for r in load(HERE / "results/manual_sample_corrections.csv")}
    for n, (word, old, new) in fixes.items():
        assert lab[n] == old, f"{n} {word}: 원본 라벨이 {lab[n]!r} 인데 수정 파일은 {old!r} 라고 한다"
        lab[n] = new
    key = load(HERE / "results/manual_sample_key.csv")
    rows: list[dict] = []
    skipped = Counter()
    for k in key:
        L = lab[k[0]]
        if L not in ("o", "x"):
            skipped[(k[2], L or "빈칸")] += 1
            continue
        v = judge(k[1])
        rows.append({"n": k[0], "word": k[1], "part": k[2], "band": k[3], "stratum": k[6], "gold": L == "o", "pos": v.verdict == "ok", "call": v.verdict, "screen": SCREEN[v.reason], "reason": v.reason, "els": " + ".join(e.text for e in v.elements)})
    lines = ["# 사람이 라벨링한 표본으로 잰 판정 (자동 생성: verify/score_manual.py)", "", f"채점에서 뺀 낱말: {dict(skipped)}", f"라벨 수정 {len(fixes)}건 (results/manual_sample_corrections.csv): " + ", ".join(f"{w} {o}→{n}" for w, o, n in fixes.values()), ""]
    summary = {}
    for part, title in (("dev", "연습용 (앞 100줄)"), ("test", "시험용 (뒤 300줄) — 주 결과")):
        sub = [r for r in rows if r["part"] == part]
        lines += [f"## {title}", ""]
        summary[part] = table(sub, "표본 그대로", lines)
        lines += ["### 층별 (Wiktionary 구분은 층 이름일 뿐 정답이 아니다)", "", "| 층 | 채점 수 | 사람: 합성어 | 그중 ‘맞음’ | 사람: 아님 | 그중 ‘맞음’(FP) |", "|---|---|---|---|---|---|"]
        for s in STRATA:
            g = [r for r in sub if r["stratum"] == s]
            o = [r for r in g if r["gold"]]
            lines.append(f"| {s} | {len(g)} | {len(o)} | {sum(r['pos'] for r in o)} | {len(g) - len(o)} | {sum(r['pos'] for r in g if not r['gold'])} |")
        lines.append("")
        if part == "test":
            rng = random.Random(7)
            est = weighted(sub, None)
            boots = [weighted(sub, rng) for _ in range(2000)]
            ci = lambda key_: (sorted(b[key_] for b in boots)[50], sorted(b[key_] for b in boots)[1949])  # noqa: E731
            lines += ["### 층 크기로 가중한 추정 (합성어 사전에 없는 Wiktionary 명사 22,251개 기준)", ""]
            for key_, name in (("prec", "정밀도"), ("rec", "재현율"), ("spec", "특이도")):
                lo, hi = ci(key_)
                lines.append(f"- {name} {pct(est[key_])} (95% 구간 {pct(lo)} ~ {pct(hi)})")
            lines += ["", "이 가중은 ‘Wiktionary 구분이 같은 낱말은 사람 판단의 비율도 비슷하다’고 가정한다. 구분이 층 이름으로만 쓰였고 정답이 아니라서, 정확한 모집단 값이 아니라 표본 그대로의 수치를 보정해서 보는 용도다.", ""]
            lines += ["### 틀린 판정", "", "**FP — 사람은 합성어가 아니라 했는데 ‘합성어 맞음’:**", ""]
            for r in rows:
                if r["part"] == part and not r["gold"] and r["pos"]:
                    lines.append(f"- `{r['word']}` → {r['els']} ({r['stratum']}, {r['band']})")
            lines += ["", "**FN — 사람은 합성어라 했는데 ‘맞음’이 아님:**", ""]
            by_reason = Counter()
            for r in rows:
                if r["part"] == part and r["gold"] and not r["pos"]:
                    by_reason[(r["call"], r["reason"])] += 1
            for (c, rs), n in by_reason.most_common():
                ex = [r["word"] for r in rows if r["part"] == part and r["gold"] and not r["pos"] and (r["call"], r["reason"]) == (c, rs)][:8]
                lines.append(f"- {CALL[c]} · {rs}: {n}개 — {', '.join(ex)}")
            lines.append("")
    (OUT / "manual_eval.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "manual_eval.json").write_text(json.dumps(to_json(rows, fixes, skipped), ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
