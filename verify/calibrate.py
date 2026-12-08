"""사람 라벨로 자동 정답(평가 낱말 목록)을 보정해서, 큰 자동 평가(처음 보는 낱말 · 시험용)와 사람 라벨을 한 결과로 합친다.

생각: 자동 평가는 낱말이 많지만(12,658개) 정답이 Wiktionary 표기라서 틀린 곳이 있고, 사람 라벨은 믿을 만하지만 적다. 그래서 자동 평가의 낱말을
(자동 정답 × 페이지 판정) 네 칸으로 나누고, 칸마다 사람이 라벨링한 낱말에서 ‘사람도 합성어라 한 비율’ p 를 잰 다음, 큰 평가의 칸 크기에 p 를 곱해
‘사람 정답으로 다시 센’ confusion matrix 를 만든다 (이중 표집으로 정답 오류를 보정하는 표준 방법).

  칸        자동 정답      페이지 판정     N(큰 평가의 낱말 수)
  TP        합성어         합성어 맞음      2,869
  FN        합성어         그 밖             1,871
  FP        합성어 아님    합성어 맞음        79      ← 오류가 몰려 있는 칸이라 전부 라벨링(전수)한다
  TN        합성어 아님    그 밖             3,732
  (없는 말) 일부러 만든 철자 틀린 낱말은 사람도 합성어가 아니라고 본다고 가정한다 (맞음 11 · 그 밖 4,096).

p 의 불확실성은 Beta 분포에서 뽑아 구간을 낸다 (전수한 칸은 p 가 고정). 큰 평가의 낱말 자체가 달라질 때의 흔들림은 N 이 커서 무시한다.
전제: 사람 라벨을 단 낱말이 같은 칸의 다른 낱말을 대표한다. 칸마다 라벨이 충분하지 않으면 보정하지 않는다(None).

이 모듈은 사람 라벨(정답)과 자동 정답(정답)과 페이지의 판정(시스템 출력)을 읽는 평가 도구다. 판정(verdict.py)은 정답을 읽지 않는다.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

from rule import final_ok

HERE = Path(__file__).resolve().parent
CELLS = ("TP", "FN", "FP", "TN")
# 칸마다 사람 라벨이 이만큼은 있어야 보정한다 (FP 칸은 전수가 목표라 거의 다)
MIN_LABELED = {"TP": 30, "FN": 30, "FP": 70, "TN": 30}


def _cell(cls: str, pos: bool) -> str:
    return ("TP" if pos else "FN") if cls == "compound" else ("FP" if pos else "TN")


def big_records() -> list[dict]:
    """큰 자동 평가(시험용 · 처음 보는 낱말)의 낱말마다: 자동 정답의 부류, 페이지가 ‘합성어 맞음’이라 했는가, 판정의 까닭, 페이지의 분해."""
    items = {}
    for line in (HERE / "data/eval_items.jsonl").open(encoding="utf-8"):
        it = json.loads(line)
        items[it["id"]] = it
    out = []
    for line in (HERE / "data/pred_on.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        it = items[r["id"]]
        if it["part"] != "test" or it["seen"]:
            continue
        v = r["verdict"]
        pos = v["status"] == "compound" and final_ok(v)
        assert pos == (v["verdict"] == "ok"), f"{it['word']}: 덤프의 판정과 규칙이 어긋난다 — predict.py 를 다시 돌려야 한다"
        out.append({"word": it["word"], "cls": it["cls"], "pos": pos, "reason": v["reason"], "split": " + ".join(e["text"] for e in v["elements"])})
    return out


def big_cells() -> tuple[dict[str, list[str]], dict[str, int]]:
    """큰 자동 평가(시험용 · 처음 보는 낱말)의 칸별 낱말 목록과, 없는 말의 (맞음 · 그 밖) 수."""
    cells: dict[str, list[str]] = {c: [] for c in CELLS}
    pseudo = {"pos": 0, "neg": 0}
    for r in big_records():
        if r["cls"] == "pseudo":
            pseudo["pos" if r["pos"] else "neg"] += 1
        else:
            cells[_cell(r["cls"], r["pos"])].append(r["word"])
    return cells, pseudo


def calibrate(human: dict[str, bool], draws: int = 4000, seed: int = 11) -> dict | None:
    """human: 낱말 → 사람이 합성어라 했는가. 칸마다 라벨이 모자라면 None."""
    cells, pseudo = big_cells()
    minimum = {c: int(os.environ.get("VF_CALIB_MIN", MIN_LABELED[c])) for c in CELLS}
    stat = {}
    for c in CELLS:
        labeled = [w for w in cells[c] if w in human]
        k = sum(human[w] for w in labeled)
        stat[c] = {"N": len(cells[c]), "n": len(labeled), "k": k}
    short = {c: s["n"] for c, s in stat.items() if s["n"] < minimum[c]}
    if short:
        return {"ready": False, "labeled": {c: s["n"] for c, s in stat.items()}, "need": minimum}
    rng = random.Random(seed)

    def counts(p: dict[str, float]) -> tuple[float, float, float, float]:
        tp = stat["TP"]["N"] * p["TP"] + stat["FP"]["N"] * p["FP"]
        fp = stat["TP"]["N"] * (1 - p["TP"]) + stat["FP"]["N"] * (1 - p["FP"]) + pseudo["pos"]
        fn = stat["FN"]["N"] * p["FN"] + stat["TN"]["N"] * p["TN"]
        tn = stat["FN"]["N"] * (1 - p["FN"]) + stat["TN"]["N"] * (1 - p["TN"]) + pseudo["neg"]
        return tp, fp, fn, tn

    def metrics(tp: float, fp: float, fn: float, tn: float) -> dict[str, float]:
        real_tn = tn - pseudo["neg"]
        real_fp = fp - pseudo["pos"]
        return {"precision": tp / (tp + fp), "recall": tp / (tp + fn), "specificity": tn / (tn + fp), "specificity_real": real_tn / (real_tn + real_fp)}

    point = {c: stat[c]["k"] / stat[c]["n"] for c in CELLS}
    est = counts(point)
    sims = []
    for _ in range(draws):
        p = {}
        for c in CELLS:
            s = stat[c]
            # 전수한 칸(N == n)은 p 가 고정이다
            p[c] = point[c] if s["N"] == s["n"] else rng.betavariate(s["k"] + 1, s["n"] - s["k"] + 1)
        sims.append(metrics(*counts(p)))
    out = {"ready": True, "pseudo": pseudo, "cells": [], "counts": dict(zip(("tp", "fp", "fn", "tn"), est)), "metrics": {}}
    for c in CELLS:
        s = stat[c]
        lo = hi = point[c]
        if s["N"] != s["n"]:
            ps = sorted(rng.betavariate(s["k"] + 1, s["n"] - s["k"] + 1) for _ in range(2000))
            lo, hi = ps[50], ps[1949]
        out["cells"].append({"name": c, "N": s["N"], "n": s["n"], "k": s["k"], "p": point[c], "lo": lo, "hi": hi, "census": s["N"] == s["n"]})
    base = metrics(*est)
    for m in base:
        v = sorted(x[m] for x in sims)
        out["metrics"][m] = {"value": base[m], "lo": v[int(0.025 * draws)], "hi": v[int(0.975 * draws) - 1]}
    return out
