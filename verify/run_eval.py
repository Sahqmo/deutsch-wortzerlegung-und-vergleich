"""평가: 페이지의 판정(data/pred_*.jsonl, predict.py) × 독립 사전 정답(gold.py) → confusion matrix 와 지표.

여기서는 시스템 자원(분해기 · HanTa · wordfreq · lexicon.sqlite)을 가져오지 않는다. 예측은 덤프에서 읽고, 규칙은 자원 없는 rule.py 로 다시 적용한다.

세 가지 행렬:
  A (참고) 단위 = 페이지가 낸 분해 하나.  예측 = 판정이 ok.      정답 = 요소가 모두 실제 단어(핵어는 명사)   ← 독립 사전
           (판정 ok = 요소 검사 rule.split_ok + 낱말 전체 검사 rule.whole_ok. 뒤의 것은 2단계에서 더했고 select_whole.py 로 dev 에서 골랐다)
  E        단위 = 그 분해의 요소 하나.    예측 = 규칙이 실제 단어로 봄.  정답 = 독립 사전의 요소 라벨
  B (주)   단위 = 입력 낱말.              예측 = 판정이 ok ('합성어 맞음').  정답 = 실제 합성어(양성) / 합성어가 아닌 낱말 · 없는 말(음성)
  철자 검사(5단계, rule.typo_reason)는 낱말 자체가 존재하는 말인가를 보는 검사라서 B 에만 들어간다. A · E 는 분해가 적절한가(rule.page_ok)만 본다.
  사전 조회(6단계, rule.lookup_reason)도 낱말 단위의 검사라서 B 에만 들어간다. 음절 경계에서 다시 나눈 낱말은 A · E 가 다시 나눈 분해를 본다.

실행(저장소 루트):
  nlp/.venv/Scripts/python -I -X utf8 verify/run_eval.py dev    # dev 만: 규칙·문턱값을 고르는 표 (test 는 읽지 않는다)
  nlp/.venv/Scripts/python -I -X utf8 verify/run_eval.py        # 전체: test 지표 → verify/results/
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from gold import DATA, SOURCES, Gold, label_of, split_label  # noqa: E402
from rule import DEFAULT, derived_reason, final_ok, head_is_noun, is_real, lookup_reason, page_ok, split_ok, typo_reason, word_ok  # noqa: E402

RESULTS = HERE / "results"
CACHE = DATA / "cache" / "gold_elements.json"
SEED = 20261206
N_BOOT = 1000
# dev 에서 훑는 문턱값 격자 (2 × 3 × 3 × 7 × 2 = 252가지)
GRID = {
    "prod": [("prod", 3), ("prod_all", 4)],  # (어느 줄을 세는가, 최소 글자 수)
    "k_prod": [1, 2, 3],
    "z_name": [3.0, 3.5, 4.0],
    "corpus": [(0, 0.0), (6, 2.0), (7, 1.5), (7, 2.0), (7, 2.5), (8, 1.5), (8, 2.0)],  # (최소 글자 수, 빈도 지수). 0 = 쓰지 않음
    "k_head": [1, 2],
}
GOLD_DEFS = {
    "main": dict(sources=SOURCES, need=2, noun_check=True),
    "no_W": dict(sources=("H", "D", "E"), need=2, noun_check=True),
    "no_E": dict(sources=("H", "W", "D"), need=2, noun_check=True),  # E 는 평가 낱말을 뽑은 자료이기도 하다
    "H_only": dict(sources=("H",), need=1, noun_check=False),
}
KEYS = ("precision", "recall", "specificity", "f1", "mcc")


# ───────────────────────── 정답 (독립 사전, 디스크에 캐시) ─────────────────────────
class GoldLabels:
    """요소(표면형, 핵어 여부, 연결요소) → 출처별 수락 여부. Hunspell 조회가 느려서 한 번 본 요소는 적어 둔다."""

    def __init__(self) -> None:
        self.version = hashlib.sha1((HERE / "forms.py").read_bytes() + (HERE / "gold.py").read_bytes()).hexdigest()[:12]
        self.memo: dict[str, dict] = {}
        if CACHE.exists():
            saved = json.loads(CACHE.read_text(encoding="utf-8"))
            if saved.get("_v") == self.version:
                self.memo = saved["memo"]
        self.gold: Gold | None = None
        self.dirty = False

    def element(self, text: str, final: bool, link: str) -> dict:
        key = f"{text}|{int(final)}|{link}"
        if key not in self.memo:
            if self.gold is None:
                self.gold = Gold()
            g = self.gold.element(text, final, link)
            self.memo[key] = {"via": g["via"], "noun": g["noun"], "final": final}
            self.dirty = True
        return self.memo[key]

    def save(self) -> None:
        if self.dirty:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps({"_v": self.version, "memo": self.memo}, ensure_ascii=False), encoding="utf-8")


def labels(r: dict, gd: str = "main") -> list[str]:
    return [label_of(g["via"], g["noun"], g["final"], **GOLD_DEFS[gd]) for g in r["g"]]


# ───────────────────────── 읽기 ─────────────────────────
def load(cond: str, parts: set[str], gl: GoldLabels) -> list[dict]:
    items = {}
    with (DATA / "eval_items.jsonl").open(encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            if it["part"] in parts:
                items[it["id"]] = it
    rows = []
    with (DATA / f"pred_{cond}.jsonl").open(encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            it = items.get(rec["id"])
            if it is None:
                continue
            v = rec["verdict"]
            assert v["input"] == it["word"], "예측 덤프가 지금의 평가 항목과 다르다: predict.py 를 다시 돌릴 것"
            split = v["status"] == "compound"
            assert "route" in v, "예측 덤프가 2단계 이전 것이다: predict.py 를 다시 돌릴 것"
            assert "near" in v, "예측 덤프가 5단계(철자 검사) 이전 것이다: predict.py 를 다시 돌릴 것"
            assert "wikt" in v, "예측 덤프가 6단계(사전 조회) 이전 것이다: predict.py 를 다시 돌릴 것"
            assert not split or (v["verdict"] == "ok") == final_ok(v), "덤프의 판정이 rule.py 와 다르다: predict.py 를 다시 돌릴 것"
            g = [gl.element(e["text"], e["final"], e["link"]) for e in v["elements"]] if split else None
            rows.append({"it": it, "v": v, "g": g, "cs": rec.get("charsplit"), "ht": rec.get("hanta")})
    assert len(rows) == len(items), f"pred_{cond}.jsonl 에 빠진 항목이 있다"
    gl.save()
    return rows


# ───────────────────────── 지표 ─────────────────────────
def rates(tp, fp, fn, tn) -> dict:
    with np.errstate(divide="ignore", invalid="ignore"):
        tp, fp, fn, tn = (np.asarray(x, dtype=float) for x in (tp, fp, fn, tn))
        return {
            "precision": tp / (tp + fp),
            "recall": tp / (tp + fn),
            "specificity": tn / (tn + fp),
            "f1": 2 * tp / (2 * tp + fp + fn),
            "mcc": (tp * tn - fp * fn) / np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)),
        }


def _num(x) -> float | None:
    return round(float(x), 4) if np.isfinite(x) else None


def evaluate(pred: list[bool], gold: list[bool], ci: bool = False) -> dict:
    p, g = np.array(pred, dtype=bool), np.array(gold, dtype=bool)
    tp, fp, fn, tn = int((p & g).sum()), int((p & ~g).sum()), int((~p & g).sum()), int((~p & ~g).sum())
    n = tp + fp + fn + tn
    out = {"n": n, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "metrics": {k: _num(v) for k, v in rates(tp, fp, fn, tn).items()}}
    if ci and n:
        # 항목을 복원추출하는 부트스트랩은 네 칸의 다항분포 추출과 같다
        cells = np.random.default_rng(SEED).multinomial(n, np.array([tp, fp, fn, tn]) / n, size=N_BOOT)
        boot = rates(cells[:, 0], cells[:, 1], cells[:, 2], cells[:, 3])
        out["ci"] = {}
        for k, v in boot.items():
            v = v[np.isfinite(v)]
            out["ci"][k] = [_num(np.percentile(v, 2.5)), _num(np.percentile(v, 97.5))] if len(v) else [None, None]
    return out


# 판정 규칙은 판정 dict(v: 요소 · 낱말 빈도 · 분해기가 경계를 찾은 길)를 받아 '합성어 맞음'인가를 답한다
def system(v: dict) -> bool:
    """분해에 대한 판정 (3단계까지의 규칙): 고유명사·파생어가 아니고(derived_reason), 요소 검사 + 낱말 전체 검사를 통과한다.
    철자 검사(5단계)는 여기에 넣지 않는다 — 낱말 단위의 검사라서 page(…, typo=True) 가 따로 건다."""
    return page_ok(v)


def whole_only(v: dict) -> bool:
    """파생어·고유명사 검사를 넣기 전(2단계)의 판정: 요소 검사 + 낱말 전체 검사."""
    return word_ok(v["elements"], v["word_zipf"], v["route"])


def elements_only(v: dict) -> bool:
    """낱말 전체 검사를 넣기 전(1단계)의 판정: 요소 검사만."""
    return split_ok(v["elements"])


def matrix_a(rows: list[dict], where=lambda r: True, judge=system, gd: str = "main", unc: str = "drop", ci: bool = False) -> dict:
    """분해 단위. unc: 'drop'(주 지표) | 'pos' | 'neg' — 정답이 불확실한 분해를 어떻게 셀 것인가."""
    pred, gold, n_unc = [], [], 0
    for r in rows:
        if r["g"] is None or not where(r):
            continue
        lab = split_label(labels(r, gd))
        if lab == "unc":
            n_unc += 1
            if unc == "drop":
                continue
            lab = unc
        pred.append(bool(judge(r["v"])))
        gold.append(lab == "pos")
    return {**evaluate(pred, gold, ci), "excluded": n_unc if unc == "drop" else 0}


def matrix_e(rows: list[dict], where=lambda r: True, ci: bool = False) -> dict:
    """요소 단위."""
    pred, gold, n_unc = [], [], 0
    for r in rows:
        if r["g"] is None or not where(r):
            continue
        for e, lab in zip(r["v"]["elements"], labels(r)):
            if lab == "uncertain":
                n_unc += 1
                continue
            pred.append(is_real(e)[0] and head_is_noun(e))
            gold.append(lab == "real")
    return {**evaluate(pred, gold, ci), "excluded": n_unc}


def page(r: dict, judge=system, scan: bool = False, typo: bool = False, lookup: bool = False, **params: object) -> bool:
    """분해기가 낸 분해에 대한 판정. scan=False 는 나눌 자리 찾기(4단계, verify/scan.py)로 찾은 분해를 없던 것으로 본다
    (1~3단계 표가 그때의 파이프라인을 그대로 보여 주도록). typo=True 는 철자 검사(5단계)에 걸린 낱말을, lookup=True 는 사전 조회(6단계)에 걸린 낱말을 '맞음'에서 뺀다.
    scan=True · typo=True · lookup=True 가 지금 페이지의 판정이다. params: 철자 검사 · 사전 조회의 값을 바꿔 보는 실험용 (typo_z · typo_routes · loan · syllable).
    음절 경계에서 다시 나눈 낱말(v["resplit"])은 다시 나누기 전의 분해도 통과하던 낱말이라, 앞 단계의 판정이 덤프의 분해로도 같게 나온다."""
    v = r["v"]
    return (v["status"] == "compound" and (scan or v.get("route") != "scan") and bool(judge(v))
            and not (typo and typo_reason(v, **params)) and not (lookup and lookup_reason(v, **params)))


stage4_page = lambda r: page(r, scan=True)  # noqa: E731 — 4단계까지의 판정 (철자 검사 넣기 전)
stage5_page = lambda r: page(r, scan=True, typo=True)  # noqa: E731 — 5단계까지의 판정 (사전 조회 넣기 전)
final_page = lambda r: page(r, scan=True, typo=True, lookup=True)  # noqa: E731 — 지금 페이지의 판정


def matrix_b(rows: list[dict], where=lambda r: True, predict=final_page, ci: bool = False) -> dict:
    """입력 낱말 단위."""
    sel = [r for r in rows if where(r)]
    return evaluate([bool(predict(r)) for r in sel], [r["it"]["cls"] == "compound" for r in sel], ci)


unseen = lambda r: not r["it"]["seen"]  # noqa: E731 — 시스템의 합성어 사전에 통째로 있지 않은 입력
seen = lambda r: r["it"]["seen"]  # noqa: E731


# ───────────────────────── 규칙 후보 (dev 에서 고른다) ─────────────────────────
def name_of(p: dict) -> str:
    corpus = f"말뭉치 {p['len_corpus']}자·{p['z_corpus']}" if p["len_corpus"] else "말뭉치 근거 없음"
    return f"합성어 {'어원' if p['prod_key'] == 'prod' else '어원+파생목록'} K={p['k_prod']} · 이름 Z={p['z_name']} · {corpus} · 핵어 K={p['k_head']}"


def whole_name(p: dict) -> str:
    short = f"{p['len_short']}자 이하 요소는 합성어 {p['k_short']}개 이상에 쓰임" if p["k_short"] else "짧은 요소 검사 없음"
    freq = f"낱말 빈도 − 요소 평균 < {p['kk']}" if p["kk"] is not None else "낱말 빈도 검사 없음"
    return f"낱말 전체 검사(글자 통계로 찾은 분해만): {short} · {freq}"


BEFORE = "낱말 전체 검사 넣기 전 (요소 검사만: 네 근거 + 핵어 세 근거)"  # 1단계의 판정


def fixed_variants() -> list[tuple[str, object]]:
    """근거를 하나씩 더해 보는 줄 (문턱값은 rule.py 의 값 그대로)."""
    return [
        ("판정 넣기 전 (분해가 나오면 모두 합성어로 봄)", lambda v: True),
        ("빈도만 (모든 요소 zipf ≥ 3.0)", lambda v: all(e["z"] >= 3.0 for e in v["elements"])),
        ("분석기만", lambda v: split_ok(v["elements"], use=("analyzer",), head_use=None)),
        ("분석기 + 합성어", lambda v: split_ok(v["elements"], use=("analyzer", "compounds"), head_use=None)),
        ("분석기 + 합성어 + 이름", lambda v: split_ok(v["elements"], use=("analyzer", "compounds", "name"), head_use=None)),
        ("네 근거 (핵어 검사 없음)", lambda v: split_ok(v["elements"], head_use=None)),
        ("네 근거 + 핵어: 분석기 첫 품사만", lambda v: split_ok(v["elements"], head_use=("top",))),
        ("네 근거 + 핵어: 분석기의 명사 읽기까지", lambda v: split_ok(v["elements"], head_use=("top", "reading"))),
        (BEFORE, elements_only),
        ("페이지의 판정 (요소 검사 + 낱말 전체 검사)", system),
    ]


def grid() -> list[dict]:
    out = []
    for key, n in GRID["prod"]:
        for k in GRID["k_prod"]:
            for z in GRID["z_name"]:
                for lc, zc in GRID["corpus"]:
                    for kh in GRID["k_head"]:
                        out.append({"prod_key": key, "len_prod": n, "k_prod": k, "z_name": z, "len_corpus": lc, "z_corpus": zc, "k_head": kh})
    return out


def score(rows: list[dict], judge) -> dict:
    return {"A": matrix_a(rows, unseen, judge), "B": matrix_b(rows, unseen, lambda r: page(r, judge))}


def selection(dev: list[dict]) -> tuple[list[dict], list[dict], dict]:
    """(근거를 더해 보는 줄, 격자에서 A MCC 가 높은 순, 가장 높은 문턱값)"""
    fixed = [{"name": name, **score(dev, judge)} for name, judge in fixed_variants()]
    ranked = sorted(
        # 요소 검사의 문턱값 격자다 (낱말 전체 검사 없이 잰다 — 그쪽은 select_whole.py 가 따로 고른다)
        ({"name": name_of(p), "params": p, **score(dev, lambda v, p=p: split_ok(v["elements"], **p))} for p in grid()),
        # A MCC → B MCC 순. 그래도 같으면 rule.py 에 미리 적어 둔 값과 같은 항목이 많은 쪽을 앞에 둔다
        key=lambda t: (t["A"]["metrics"]["mcc"] or -1, t["B"]["metrics"]["mcc"] or -1, sum(DEFAULT[k] == v for k, v in t["params"].items())),
        reverse=True,
    )
    return fixed, ranked, ranked[0]["params"]


def selection_table(rows: list[dict]) -> str:
    return md(["규칙", *[f"A {h}" for h in HEAD], "B 정밀도", "B 재현율", "B 특이도", "B MCC"],
              [[t["name"], *cells(t["A"]), *(f3(t["B"]["metrics"][k]) for k in ("precision", "recall", "specificity", "mcc"))] for t in rows])


def charsplit_threshold(dev: list[dict]) -> float:
    """CharSplit 점수의 문턱값: dev 에서 행렬 B 의 MCC 가 가장 높은 값."""
    best = (-2.0, 0.0)
    for t in np.arange(-1.0, 1.01, 0.1):
        m = matrix_b(dev, unseen, lambda r, t=t: r["cs"]["cut"] is not None and r["cs"]["score"] >= t)["metrics"]["mcc"] or -1
        best = max(best, (m, round(float(t), 1)))
    return best[1]


# ───────────────────────── 표 ─────────────────────────
def f3(x) -> str:
    return "–" if x is None else f"{x:.3f}"


def cells(ev: dict) -> list:
    return [ev["n"], ev["tp"], ev["fp"], ev["fn"], ev["tn"], *(f3(ev["metrics"][k]) for k in KEYS)]


def ci_cells(ev: dict) -> list:
    return [f"{f3(ev['metrics'][k])} [{f3(ev['ci'][k][0])}, {f3(ev['ci'][k][1])}]" for k in KEYS]


def md(head: list, rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(map(str, head)) + " |", "|" + "|".join("---" for _ in head) + "|", *("| " + " | ".join(map(str, r)) + " |" for r in rows)])


HEAD = ["n", "TP", "FP", "FN", "TN", "정밀도", "재현율", "특이도", "F1", "MCC"]


def show_split(v: dict) -> str:
    return " + ".join(e["text"] + (f"·{e['link']}·" if e["link"] else "") for e in v["elements"])


def cuts_of(v: dict) -> set[int] | None:
    pos, out = 0, set()
    for e in v["elements"][:-1]:
        pos += len(e["text"]) + len(e["link"])
        out.add(pos)
    total = pos + len(v["elements"][-1]["text"])
    return out if total == len(v["word"]) else None


def bins(r: dict) -> dict[str, str]:
    v, n = r["v"], len(r["v"]["word"])
    z = v["word_zipf"]
    return {
        "입력 부류": {"compound": "실제 합성어", "noncompound": "합성어가 아닌 낱말", "pseudo": "없는 말"}[r["it"]["cls"]],
        "요소 수": "2" if len(v["elements"]) == 2 else "3 이상",
        "연결요소": "있음" if any(e["link"] for e in v["elements"]) else "없음",
        "낱말 길이": "8자 이하" if n <= 8 else "9–12자" if n <= 12 else "13–16자" if n <= 16 else "17자 이상",
        "낱말 빈도(zipf)": "0 (말뭉치에 없음)" if z == 0 else "0–2" if z <= 2 else "2–3" if z <= 3 else "3 초과",
        "합성어 사전 등재": "있음" if r["it"]["seen"] else "없음",
    }


# ───────────────────────── 낱말 전체 검사 (2단계): 넣기 전과 뒤 ─────────────────────────
WHOLE_REASONS = ("short", "frequent")
# 1단계의 test 오류에서 눈에 띈, 누가 봐도 합성어가 아닌데 통과하던 낱말. 화면의 요약 문장이 예로 든다 (이번 실행에서 실제로 그런 것만)
PLAIN_NAMED = ("Programm", "Strand", "Wermut", "Sandale", "Holunder", "Zinnober")


def stage2(rows: list[dict]) -> dict:
    """같은 낱말(unseen)에 1단계의 판정(요소 검사만)과 지금의 판정을 함께 매겨 견준다.
    새 판정의 '합성어 맞음'은 옛 판정의 '합성어 맞음'의 부분집합이라, 낱말마다 (정답, 옛 판정, 새 판정)은 여섯 가지 중 하나다.
    그 여섯 칸을 다항분포로 다시 뽑아(항목을 복원추출하는 부트스트랩과 같다) 두 판정의 차이의 95% 구간을 낸다."""
    sel = [r for r in rows if unseen(r)]
    gold = np.array([r["it"]["cls"] == "compound" for r in sel])
    old = np.array([page(r, elements_only) for r in sel])
    new = np.array([page(r, whole_only) for r in sel])
    assert not (new & ~old).any()
    cls = np.array([r["it"]["cls"] for r in sel])
    # 낱말 빈도 검사를 켠 판정(꺼 두기 전의 규칙). 지금의 판정에서 더 막기만 하므로 지금의 부분집합이다
    plus = np.array([page(r, lambda v: word_ok(v["elements"], v["word_zipf"], v["route"], kk=0.0)) for r in sel])
    assert not (plus & ~new).any()
    # 칸: (정답 양성, 둘 다 통과) (양성, 옛 것만) (양성, 둘 다 아님) (음성, 둘 다) (음성, 옛 것만) (음성, 둘 다 아님)
    six = np.array([int((gold & new).sum()), int((gold & old & ~new).sum()), int((gold & ~old).sum()),
                    int((~gold & new).sum()), int((~gold & old & ~new).sum()), int((~gold & ~old).sum())])
    draw = np.random.default_rng(SEED + 6).multinomial(len(sel), six / len(sel), size=N_BOOT)

    def both(c):  # → (옛 판정의 지표, 새 판정의 지표)
        o = rates(c[..., 0] + c[..., 1], c[..., 3] + c[..., 4], c[..., 2], c[..., 5])
        n = rates(c[..., 0], c[..., 3], c[..., 1] + c[..., 2], c[..., 4] + c[..., 5])
        return o, n

    o, n = both(draw)
    diff = {}
    for k in KEYS:
        d = (n[k] - o[k])[np.isfinite(n[k] - o[k])]
        point = both(six)
        diff[k] = {"delta": _num(point[1][k] - point[0][k]), "ci": [_num(np.percentile(d, 2.5)), _num(np.percentile(d, 97.5))]}
    classes = ("compound", "noncompound", "pseudo")
    moved = {
        "short": {c: int((old & ~new & (cls == c)).sum()) for c in classes},  # 짧은 요소 검사가 막은 낱말 (요소 검사는 통과했지만 낱말 전체 검사에 걸림)
        "frequent": {c: int((new & ~plus & (cls == c)).sum()) for c in classes},  # 꺼 둔 낱말 빈도 검사를 켜면 지금 통과하는 낱말 중 더 막힐 것
    }
    route = Counter((r["v"]["route"], r["it"]["cls"] == "compound") for r in sel if page(r, elements_only))
    return {
        "before": evaluate(list(old), list(gold), ci=True),
        "after": evaluate(list(new), list(gold), ci=True),
        "diff": diff,
        "moved": moved,  # short = 낱말 전체 검사(짧은 요소)에 걸린 낱말, frequent = 꺼 둔 낱말 빈도 검사를 켜면 더 걸릴 낱말. 입력 부류별
        "plus": evaluate(list(plus), list(gold), ci=True),  # 낱말 빈도 검사까지 켠 판정
        "plus_diff": paired(list(gold), list(plus), list(new), 9),  # 켠 것 − 지금(꺼 둔 것), 같은 낱말에서
        "only": {  # 검사를 하나씩만 켰을 때
            "short": evaluate([page(r, lambda v: word_ok(v["elements"], v["word_zipf"], v["route"], kk=None)) for r in sel], list(gold)),
            "frequent": evaluate([page(r, lambda v: word_ok(v["elements"], v["word_zipf"], v["route"], k_short=0, kk=0.0)) for r in sel], list(gold)),
        },
        # 요소 검사를 통과한 분해가 어느 길에서 나왔나 (검사 전): [실제 합성어, 그 밖]
        "routes": {k: [route[(k, True)], route[(k, False)]] for k in ("lexicon", "analyzer", "stats")},
    }


# ───────────────────────── 파생어·고유명사 검사 (3단계): 넣기 전과 뒤 ─────────────────────────
STAGE3_VARIANTS = (  # (이름, 규칙 값). 하나씩만 켠 것과 모두 켠 것(페이지의 판정)
    ("proper", {"prefix": [], "suffix": False}),
    ("prefix_insep", {"proper": False, "prefix": ["insep"], "suffix": False}),
    ("prefix", {"proper": False, "suffix": False}),
    ("suffix", {"proper": False, "prefix": []}),
    ("all", {}),
)


def derivation_detail(v: dict) -> str:
    if derived_reason(v) == "proper":
        return "고유명사"
    return ", ".join(f"{d['base']} + -{d['affix']}" if d["kind"] == "suffix" else f"{d['affix']}- + {d['base']}" for d in v.get("derivation", [])) or "–"


def stage3(rows: list[dict]) -> dict:
    """같은 낱말(unseen)에 2단계의 판정과 파생어·고유명사 검사를 넣은 판정을 함께 매겨 견준다. 새 판정의 '합성어 맞음'은 옛 판정의 부분집합이다.
    검사를 하나씩만 켠 판정도 같은 낱말에 매겨 각각이 얼마나 보태는지 본다."""
    sel = [r for r in rows if unseen(r)]
    gold = np.array([r["it"]["cls"] == "compound" for r in sel])
    cls = np.array([r["it"]["cls"] for r in sel])
    old = np.array([page(r, whole_only) for r in sel])
    classes = ("compound", "noncompound", "pseudo")
    variants, pos = {}, {}
    for n, (name, kw) in enumerate(STAGE3_VARIANTS):
        new = np.array([page(r, lambda v, kw=kw: page_ok(v, **kw)) for r in sel])
        assert not (new & ~old).any()
        pos[name] = new
        variants[name] = {**evaluate(list(new), list(gold)),
                          "diff": paired(list(gold), list(new), list(old), 10 + n),  # 이 판정 − 2단계 판정, 같은 낱말에서
                          "moved": {c: int((old & ~new & (cls == c)).sum()) for c in classes}}  # 2단계는 통과시켰지만 이 판정이 막는 낱말, 입력 부류별
    new = pos["all"]
    flagged = Counter((derived_reason(r["v"]), r["it"]["cls"]) for r in sel if derived_reason(r["v"]))  # 2단계 판정과 무관하게 이 검사가 '합성어 아님'으로 정하는 낱말
    # 합성어 사전이 합성어로 적어 둔 낱말은 사전을 따른다(lexicon_wins). 그 때문에 파생어 판정을 면한 낱말 수 (입력 전체, 부류별)
    kept = Counter(r["it"]["cls"] for r in rows if derived_reason(r["v"], lexicon_wins=False) and not derived_reason(r["v"]))
    cut = [r for r, o, n in zip(sel, old, new) if o and not n]  # 2단계는 통과시켰지만 3단계가 막는 낱말
    ex = lambda r: {"word": r["it"]["word"], "cls": r["it"]["cls"], "split": show_split(r["v"]) if r["v"]["elements"] else "–", "reason": derived_reason(r["v"]), "detail": derivation_detail(r["v"])}  # noqa: E731
    fixed = sorted((r for r in cut if r["it"]["cls"] != "compound"), key=lambda r: r["it"]["word"])
    lost = sorted((r for r in cut if r["it"]["cls"] == "compound"), key=lambda r: r["it"]["word"])
    rng = random.Random(SEED + 20)
    return {
        "before": evaluate(list(old), list(gold), ci=True),
        "after": evaluate(list(new), list(gold), ci=True),
        "diff": paired(list(gold), list(new), list(old), 9 + len(STAGE3_VARIANTS) + 1),
        "only": variants,
        "flagged": {k: {c: flagged[(k, c)] for c in classes} for k in ("proper", "prefix", "suffix")},
        "kept_by_lexicon": {c: kept[c] for c in classes},
        "examples": {"fixed": [ex(r) for r in rng.sample(fixed, min(14, len(fixed)))], "lost": [ex(r) for r in rng.sample(lost, min(14, len(lost)))],
                     "lost_all": [ex(r) for r in lost]},
    }


def stage3_table(s: dict) -> str:
    names = {"proper": "고유명사 검사만", "prefix_insep": "전철 파생: 비분리 전철만", "prefix": "전철 파생: 분리 전철까지", "suffix": "접미사 파생 검사만", "all": "모두 켠 것 (페이지의 판정)"}
    rows = [["2단계 판정 (이 검사들을 넣기 전)", *cells(s["before"])]] + [[names[k], *cells(v)] for k, v in s["only"].items()]
    labels = ("정밀도", "재현율", "특이도", "F1", "MCC")
    lines = [md(["판정", *HEAD], rows), ""]
    for k, v in s["only"].items():
        d = v["diff"]
        lines.append(f"- {names[k]} − 2단계 (95% 구간): " + " · ".join(f"{lab} {d[m]['delta']:+.3f} [{d[m]['ci'][0]:+.3f}, {d[m]['ci'][1]:+.3f}]" for m, lab in zip(KEYS, labels)))
    lines += ["", md(["검사", "실제 합성어 (잘못 막음)", "합성어가 아닌 낱말 (거름)", "없는 말 (거름)"],
                     [[names[k], v["moved"]["compound"], v["moved"]["noncompound"], v["moved"]["pseudo"]] for k, v in s["only"].items()]), "",
              md(["이 검사가 '합성어 아님'으로 정한 낱말 (2단계 판정과 무관)", "실제 합성어", "합성어가 아닌 낱말", "없는 말"],
                 [[{"proper": "고유명사", "prefix": "전철 파생", "suffix": "접미사 파생"}[k], v["compound"], v["noncompound"], v["pseudo"]] for k, v in s["flagged"].items()]), "",
              f"합성어 사전을 따라 파생어 판정을 면한 낱말(입력 전체): {s['kept_by_lexicon']}"]
    return "\n".join(lines)


STAGE4_PARAMS = {"min_piece": 3, "short_prod": 10, "max_parts": 3, "reasons": ["simplex", "unknown", "unverified"]}  # verify/scan.py 의 SCAN_DEFAULT · verdict.SCAN_REASONS 와 같은 값 (평가는 판정 코드를 불러오지 않으므로 옮겨 적었다)


def stage4(rows: list[dict]) -> dict:
    """같은 낱말(unseen)에 3단계까지의 판정과 나눌 자리 찾기(4단계)를 넣은 판정을 함께 매겨 견준다 (철자 검사는 넣기 전).
    나눌 자리 찾기는 분해기가 나눌 자리를 못 찾은 낱말만 건드려서, 옛 '합성어 맞음'은 그대로이고 새로 맞음이 되는 낱말만 늘어난다."""
    sel = [r for r in rows if unseen(r)]
    gold = np.array([r["it"]["cls"] == "compound" for r in sel])
    cls = np.array([r["it"]["cls"] for r in sel])
    old = np.array([page(r) for r in sel])
    new = np.array([stage4_page(r) for r in sel])
    assert not (old & ~new).any()
    added = new & ~old
    in_corpus = np.array([r["v"]["word_zipf"] > 0 for r in sel])
    classes = ("compound", "noncompound", "pseudo")
    ex = lambda r: {"word": r["it"]["word"], "cls": r["it"]["cls"], "split": show_split(r["v"]), "evidence": " ".join(e["why"] or "-" for e in r["v"]["elements"])}  # noqa: E731
    pool = [r for r, a in zip(sel, added) if a]
    tp = sorted((r for r in pool if r["it"]["cls"] == "compound"), key=lambda r: r["it"]["word"])
    fp = sorted((r for r in pool if r["it"]["cls"] != "compound"), key=lambda r: r["it"]["word"])
    rng = random.Random(SEED + 40)
    return {
        "before": evaluate(list(old), list(gold), ci=True),
        "after": evaluate(list(new), list(gold), ci=True),
        "diff": paired(list(gold), list(new), list(old), 40),  # 지금 판정 − 3단계 판정, 같은 낱말에서
        "added": {c: {"in_corpus": int((added & (cls == c) & in_corpus).sum()), "no_corpus": int((added & (cls == c) & ~in_corpus).sum())} for c in classes},  # 새로 '맞음'이 된 낱말: 부류별, 말뭉치에 있나
        "examples": {"tp": [ex(r) for r in rng.sample(tp, min(14, len(tp)))], "fp": [ex(r) for r in fp], "fp_all": len(fp)},
    }


def stage4_table(s: dict) -> str:
    labels = ("정밀도", "재현율", "특이도", "F1", "MCC")
    d = s["diff"]
    lines = [md(["판정", *HEAD], [["3단계 판정 (나눌 자리 찾기 넣기 전)", *cells(s["before"])], ["나눌 자리 찾기까지 (4단계 판정)", *cells(s["after"])]]), "",
             "- 4단계 − 3단계 (95% 구간): " + " · ".join(f"{lab} {d[m]['delta']:+.3f} [{d[m]['ci'][0]:+.3f}, {d[m]['ci'][1]:+.3f}]" for m, lab in zip(KEYS, labels)), "",
             md(["새로 '합성어 맞음'이 된 낱말", "실제 합성어", "합성어가 아닌 낱말", "없는 말"],
                [["말뭉치에 있음 (분석기가 한 단어로 읽음)", *(s["added"][c]["in_corpus"] for c in ("compound", "noncompound", "pseudo"))],
                 ["말뭉치에 없음", *(s["added"][c]["no_corpus"] for c in ("compound", "noncompound", "pseudo"))]]), ""]
    return "\n".join(lines)


# ───────────────────────── 철자 검사 (5단계): 넣기 전과 뒤 ─────────────────────────
STAGE5_VARIANTS = (  # (이름, 규칙 값). 페이지의 값(rule.DEFAULT)과, dev 에서 견준 다른 값들
    ("page", {}),
    ("no_tail", {"typo_tail": False}),  # 처음 만든 값: 끝 글자 이웃은 세지 않는다
    ("scan_1.5", {"typo_z": 1.5}),
    ("scan_2.0", {"typo_z": 2.0}),
    ("all_1.0", {"typo_routes": ["analyzer", "stats", "scan"]}),
    ("all_2.0", {"typo_z": 2.0, "typo_routes": ["analyzer", "stats", "scan"]}),  # 처음 제안한 값 (모든 길 · 이웃 빈도 2.0 이상)
)
STAGE5_NAMES = {"page": "페이지의 값: 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.0", "no_tail": "끝 글자 이웃은 세지 않음 (나눌 자리 찾기만 · ≥ 1.0)", "scan_1.5": "나눌 자리 찾기만 · 이웃 빈도 ≥ 1.5", "scan_2.0": "나눌 자리 찾기만 · 이웃 빈도 ≥ 2.0",
                "all_1.0": "모든 길 · 이웃 빈도 ≥ 1.0", "all_2.0": "모든 길 · 이웃 빈도 ≥ 2.0 (처음 제안한 값)"}


def stage5(rows: list[dict]) -> dict:
    """같은 낱말(unseen)에 4단계까지의 판정과 철자 검사(5단계)를 넣은 판정(페이지의 판정)을 함께 매겨 견준다. 새 '합성어 맞음'은 옛 것의 부분집합이다.
    철자 검사: 낱말이 말뭉치에도 합성어 사전에도 없고 글자 하나만 다른 낱말이 말뭉치에 있으면 오타로 보고 '합성어 맞음'을 주지 않는다 (rule.typo_reason)."""
    sel = [r for r in rows if unseen(r)]
    gold = np.array([r["it"]["cls"] == "compound" for r in sel])
    cls = np.array([r["it"]["cls"] for r in sel])
    old = np.array([stage4_page(r) for r in sel])
    classes = ("compound", "noncompound", "pseudo")
    variants, pos = {}, {}
    for n, (name, kw) in enumerate(STAGE5_VARIANTS):
        new = np.array([page(r, scan=True, typo=True, **kw) for r in sel])
        assert not (new & ~old).any()
        pos[name] = new
        variants[name] = {**evaluate(list(new), list(gold)), "diff": paired(list(gold), list(new), list(old), 51 + n),  # 이 판정 − 4단계 판정, 같은 낱말에서
                          "moved": {c: int((old & ~new & (cls == c)).sum()) for c in classes}}  # 4단계는 통과시켰지만 이 판정이 막는 낱말, 입력 부류별
    new = pos["page"]
    cut = [r for r, o, n in zip(sel, old, new) if o and not n]
    nb = lambda r: r["v"].get("hint") or {}  # noqa: E731 — 걸리게 한 이웃 (rule.typo_neighbor)
    ex = lambda r: {"word": r["it"]["word"], "cls": r["it"]["cls"], "split": show_split(r["v"]), "near": nb(r).get("form", ""), "near_z": nb(r).get("z"), "edit": nb(r).get("edit", "")}  # noqa: E731
    lost = sorted((r for r in cut if r["it"]["cls"] == "compound"), key=lambda r: r["it"]["word"])
    real = sorted((r for r in cut if r["it"]["cls"] == "noncompound"), key=lambda r: r["it"]["word"])
    made = sorted((r for r in cut if r["it"]["cls"] == "pseudo"), key=lambda r: r["it"]["word"])
    left = sorted((r for r, n in zip(sel, new) if n and r["it"]["cls"] == "pseudo"), key=lambda r: r["it"]["word"])  # 철자 검사를 넣고도 '합성어 맞음'인 없는 말
    hinted = Counter(r["it"]["cls"] for r, n in zip(sel, new) if n and r["v"].get("hint"))  # 판정은 '맞음' 그대로이고 화면에 안내만 붙는 낱말
    rng = random.Random(SEED + 50)
    return {
        "before": evaluate(list(old), list(gold), ci=True),
        "after": evaluate(list(new), list(gold), ci=True),
        "diff": paired(list(gold), list(new), list(old), 50),  # 5단계 − 4단계, 같은 낱말에서
        "only": variants,
        "pseudo_before": int((old & (cls == "pseudo")).sum()), "pseudo_after": int((new & (cls == "pseudo")).sum()), "pseudo_all": int((cls == "pseudo").sum()),
        "hinted": {c: hinted[c] for c in classes},
        "examples": {"lost": [ex(r) for r in lost], "real": [ex(r) for r in real], "made": [ex(r) for r in rng.sample(made, min(14, len(made)))],
                     "left": [{"word": r["it"]["word"], "split": show_split(r["v"]), "route": r["v"]["route"], "hint": (r["v"].get("hint") or {}).get("form", "")} for r in rng.sample(left, min(14, len(left)))]},
    }


def stage5_table(s: dict) -> str:
    labels = ("정밀도", "재현율", "특이도", "F1", "MCC")
    d = s["diff"]
    rows = [["4단계 판정 (철자 검사 넣기 전)", *cells(s["before"])]] + [[STAGE5_NAMES[k], *cells(v)] for k, v in s["only"].items()]
    lines = [md(["판정", *HEAD], rows), "",
             "- 5단계 − 4단계 (95% 구간): " + " · ".join(f"{lab} {d[m]['delta']:+.3f} [{d[m]['ci'][0]:+.3f}, {d[m]['ci'][1]:+.3f}]" for m, lab in zip(KEYS, labels)), "",
             md(["철자 검사가 막는 낱말 (4단계는 통과)", "실제 합성어 (잘못 막음)", "합성어가 아닌 낱말 (거름)", "없는 말 (거름)"],
                [[STAGE5_NAMES[k], v["moved"]["compound"], v["moved"]["noncompound"], v["moved"]["pseudo"]] for k, v in s["only"].items()]), "",
             f"- '합성어 맞음'을 받은 없는 말: {s['pseudo_before']}개 → {s['pseudo_after']}개 (없는 말 {s['pseudo_all']}개 중)",
             f"- 판정은 '합성어 맞음' 그대로이고 화면에 안내만 붙는 낱말 (글자 하나만 다른 낱말이 말뭉치에 있음, 빈도 지수 {DEFAULT['hint_z']} 이상): "
             f"실제 합성어 {s['hinted']['compound']} · 합성어가 아닌 낱말 {s['hinted']['noncompound']} · 없는 말 {s['hinted']['pseudo']}", ""]
    return "\n".join(lines)


# ───────────────────────── 사전 조회 (6단계): 넣기 전과 뒤 ─────────────────────────
STAGE6_VARIANTS = (  # (이름, 규칙 값). 페이지의 값(rule.DEFAULT)과, dev 에서 견준 다른 값들
    ("page", {}),
    ("loan_only", {"syllable": False}),
    ("syllable_only", {"loan": None}),
    ("broad", {"loan": "broad"}),
)
STAGE6_NAMES = {"page": "페이지의 값: 차용 표지(좁게) + 음절 경계", "loan_only": "차용 표지만 (좁게)", "syllable_only": "음절 경계만", "broad": "차용 표지 넓게 + 음절 경계"}
LOOKUP_LABEL = {"loan": "어원란이 차용어라고 적음", "syllable": "나눈 자리가 음절 경계가 아님"}


def stage6(rows: list[dict]) -> dict:
    """같은 낱말(unseen)에 5단계까지의 판정과 사전 조회(6단계)를 넣은 판정(페이지의 판정)을 함께 매겨 견준다. 새 '합성어 맞음'은 옛 것의 부분집합이다.
    사전 조회: 낱말이 독일어판 Wiktionary 표제어이면, 어원란이 차용어라고 적었거나 나눈 자리가 사전의 음절 경계가 아닐 때 '합성어 맞음'을 주지 않는다 (rule.lookup_reason)."""
    sel = [r for r in rows if unseen(r)]
    gold = np.array([r["it"]["cls"] == "compound" for r in sel])
    cls = np.array([r["it"]["cls"] for r in sel])
    old = np.array([stage5_page(r) for r in sel])
    classes = ("compound", "noncompound", "pseudo")
    variants, pos = {}, {}
    for n, (name, kw) in enumerate(STAGE6_VARIANTS):
        new = np.array([page(r, scan=True, typo=True, lookup=True, **kw) for r in sel])
        assert not (new & ~old).any()
        pos[name] = new
        variants[name] = {**evaluate(list(new), list(gold)), "diff": paired(list(gold), list(new), list(old), 61 + n),  # 이 판정 − 5단계 판정, 같은 낱말에서
                          "moved": {c: int((old & ~new & (cls == c)).sum()) for c in classes}}  # 5단계는 통과시켰지만 이 판정이 막는 낱말, 입력 부류별
    new = pos["page"]
    assert all(bool(n) == (r["v"]["verdict"] == "ok") for r, n in zip(sel, new))  # 덤프의 판정과 같다
    cut = [r for r, o, n in zip(sel, old, new) if o and not n]
    why = Counter((lookup_reason(r["v"]), r["it"]["cls"]) for r in cut)
    syl = lambda v: "·".join(v["wikt"]["syll"][0]) if v.get("wikt") and v["wikt"]["syll"] else ""  # noqa: E731
    ex = lambda r: {"word": r["it"]["word"], "cls": r["it"]["cls"], "split": show_split(r["v"]), "reason": lookup_reason(r["v"]), "syll": syl(r["v"])}  # noqa: E731
    lost = sorted((r for r in cut if r["it"]["cls"] == "compound"), key=lambda r: r["it"]["word"])
    real = sorted((r for r in cut if r["it"]["cls"] != "compound"), key=lambda r: r["it"]["word"])
    again = sorted((r for r in sel if r["v"].get("resplit")), key=lambda r: r["it"]["word"])  # 음절 경계에서 다시 나눠 '합성어 맞음'을 지킨 낱말
    left = sorted((r for r, n in zip(sel, new) if n and r["it"]["cls"] == "noncompound"), key=lambda r: r["it"]["word"])  # 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말
    renamed = Counter(r["it"]["cls"] for r, o in zip(sel, old) if not o and r["v"]["reason"] == "loan")  # 통과하지 못하던 낱말인데 까닭이 '외래어'로 바뀐 것
    rng = random.Random(SEED + 60)
    return {
        "before": evaluate(list(old), list(gold), ci=True),
        "after": evaluate(list(new), list(gold), ci=True),
        "diff": paired(list(gold), list(new), list(old), 60),  # 지금 − 5단계, 같은 낱말에서
        "only": variants,
        "why": {k: {c: why[(k, c)] for c in classes} for k in ("loan", "syllable")},
        "headwords": {c: {"all": int((cls == c).sum()), "listed": sum(1 for r in sel if r["it"]["cls"] == c and r["v"].get("wikt")),
                          "passing": sum(1 for r, o in zip(sel, old) if o and r["it"]["cls"] == c and r["v"].get("wikt"))} for c in classes},
        "renamed": {c: renamed[c] for c in classes},
        "resplit": {c: sum(1 for r in again if r["it"]["cls"] == c) for c in classes},
        "left_real": len(left),
        "examples": {"lost": [ex(r) for r in lost], "real": [ex(r) for r in real],
                     "resplit": [{"word": r["it"]["word"], "cls": r["it"]["cls"], "before": r["v"]["first_split"], "after": show_split(r["v"]), "syll": syl(r["v"])} for r in again],
                     "left": [{"word": r["it"]["word"], "split": show_split(r["v"]), "route": r["v"]["route"], "listed": bool(r["v"].get("wikt"))} for r in rng.sample(left, min(20, len(left)))]},
    }


def stage6_table(s: dict) -> str:
    labels = ("정밀도", "재현율", "특이도", "F1", "MCC")
    d = s["diff"]
    h = s["headwords"]
    rows = [["5단계 판정 (사전 조회 넣기 전)", *cells(s["before"])]] + [[STAGE6_NAMES[k], *cells(v)] for k, v in s["only"].items()]
    lines = [md(["판정", *HEAD], rows), "",
             "- 지금 − 5단계 (95% 구간): " + " · ".join(f"{lab} {d[m]['delta']:+.3f} [{d[m]['ci'][0]:+.3f}, {d[m]['ci'][1]:+.3f}]" for m, lab in zip(KEYS, labels)), "",
             md(["사전 조회가 막는 낱말 (5단계는 통과)", "실제 합성어 (잘못 막음)", "합성어가 아닌 낱말 (거름)", "없는 말 (거름)"],
                [[STAGE6_NAMES[k], v["moved"]["compound"], v["moved"]["noncompound"], v["moved"]["pseudo"]] for k, v in s["only"].items()]), "",
             md(["걸린 까닭 (페이지의 값)", "실제 합성어", "합성어가 아닌 낱말", "없는 말"], [[LOOKUP_LABEL[k], *(s["why"][k][c] for c in ("compound", "noncompound", "pseudo"))] for k in ("loan", "syllable")]), "",
             md(["입력 부류", "낱말 수", "사전 표제어(굴절형 포함)", "그 가운데 5단계에서 '합성어 맞음'"], [[c, h[c]["all"], h[c]["listed"], h[c]["passing"]] for c in ("compound", "noncompound", "pseudo")]), "",
             f"- 음절 경계에서 다시 나눠 '합성어 맞음'을 지킨 낱말: 실제 합성어 {s['resplit']['compound']} · 합성어가 아닌 낱말 {s['resplit']['noncompound']} · 없는 말 {s['resplit']['pseudo']}",
             f"- 원래 통과하지 못하던 낱말인데 까닭이 '외래어'로 바뀐 것(판정은 그대로 음성): 실제 합성어 {s['renamed']['compound']} · 합성어가 아닌 낱말 {s['renamed']['noncompound']} · 없는 말 {s['renamed']['pseudo']}",
             f"- 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말: {s['left_real']}개", ""]
    return "\n".join(lines)


def paired(gold: list, a: list, b: list, seed: int) -> dict:
    """같은 낱말에 매긴 두 판정 a, b 의 지표 차이(a − b)와 95% 구간. (정답, a, b)의 여덟 칸을 다항분포로 다시 뽑는다(항목을 복원추출하는 부트스트랩과 같다)."""
    g, a, b = (np.asarray(x, dtype=bool) for x in (gold, a, b))
    combos = [(gi, ai, bi) for gi in (True, False) for ai in (True, False) for bi in (True, False)]
    counts = np.array([int(((g == gi) & (a == ai) & (b == bi)).sum()) for gi, ai, bi in combos])
    draw = np.random.default_rng(SEED + seed).multinomial(len(g), counts / len(g), size=N_BOOT)

    def metrics(c, which):  # which: 1 = a, 2 = b
        cell = lambda gi, pi: sum(c[..., i] for i, combo in enumerate(combos) if combo[0] == gi and combo[which] == pi)  # noqa: E731
        return rates(cell(True, True), cell(False, True), cell(True, False), cell(False, False))

    out = {"differ": int((a != b).sum()), "only_a_right": int(((a == g) & (b != g)).sum()), "only_b_right": int(((b == g) & (a != g)).sum())}
    for k in KEYS:
        d = metrics(draw, 1)[k] - metrics(draw, 2)[k]
        d = d[np.isfinite(d)]
        out[k] = {"delta": _num(metrics(counts, 1)[k] - metrics(counts, 2)[k]), "ci": [_num(np.percentile(d, 2.5)), _num(np.percentile(d, 97.5))]}
    return out


def stage2_table(s: dict) -> str:
    rows = [["넣기 전 (요소 검사만)", *cells(s["before"])], ["넣은 뒤 (페이지의 판정: 짧은 요소 검사)", *cells(s["after"])],
            ["낱말 빈도 검사까지 켠 것 (꺼 둠)", *cells(s["plus"])], ["낱말 빈도 검사만 켠 것 (참고)", *cells(s["only"]["frequent"])]]
    d = s["diff"]
    pd = s["plus_diff"]
    return "\n".join([
        md(["판정", *HEAD], rows), "",
        "뒤 − 전 (95% 구간, 같은 낱말에서 견준 부트스트랩): " + " · ".join(f"{name} {d[k]['delta']:+.3f} [{d[k]['ci'][0]:+.3f}, {d[k]['ci'][1]:+.3f}]"
                                                         for k, name in zip(KEYS, ("정밀도", "재현율", "특이도", "F1", "MCC"))), "",
        "낱말 빈도 검사를 켜면 − 지금 (95% 구간, 같은 낱말에서 견준 부트스트랩): " + " · ".join(f"{name} {pd[k]['delta']:+.3f} [{pd[k]['ci'][0]:+.3f}, {pd[k]['ci'][1]:+.3f}]"
                                                                  for k, name in zip(KEYS, ("정밀도", "재현율", "특이도", "F1", "MCC"))), "",
        md(["검사", "실제 합성어 (잘못 막음)", "합성어가 아닌 낱말 (거름)", "없는 말 (거름)"],
           [[{"short": "짧은 요소 검사 (지금 판정에 걸림)", "frequent": "낱말 빈도 검사 (꺼 둠: 켜면 더 걸릴 낱말)"}[w], m["compound"], m["noncompound"], m["pseudo"]] for w, m in s["moved"].items()]), "",
        md(["요소 검사를 통과한 분해가 나온 길", "실제 합성어", "그 밖 (잘못 통과)"], [[k, *v] for k, v in s["routes"].items()]),
    ])


# ───────────────────────── 실행 ─────────────────────────
def run_dev() -> None:
    gl = GoldLabels()
    dev = load("on", {"dev"}, gl)
    fixed, ranked, best = selection(dev)
    print("dev 에서 규칙 고르기 — 합성어 사전에 없는 입력(unseen)\n")
    print(selection_table(fixed))
    print(f"\n문턱값 격자 {len(ranked)}가지 중 A MCC 가 높은 20가지\n")
    print(selection_table(ranked[:20]))
    same = all(DEFAULT[k] == v for k, v in best.items())
    print(f"\n요소 검사 격자 1위: {best}\nrule.py 의 값: {DEFAULT}\n→ {'같다' if same else '다르다: rule.py 의 DEFAULT 를 고치고 predict.py 를 다시 돌릴 것'}")
    print("(낱말 전체 검사의 값 len_short · k_short · kk 는 select_whole.py 가 dev 에서 고른다)")
    print("\n낱말 전체 검사 넣기 전과 뒤 (dev, unseen, 행렬 B)\n")
    print(stage2_table(stage2(dev)))
    print("\n파생어·고유명사 검사 넣기 전과 뒤 (dev, unseen, 행렬 B)\n")
    s3 = stage3(dev)
    print(stage3_table(s3))
    print("\n막히는 실제 합성어 (dev):", [(e["word"], e["detail"]) for e in s3["examples"]["lost_all"]])
    print("\n나눌 자리 찾기(4단계) 넣기 전과 뒤 (dev, unseen, 행렬 B)\n")
    print(stage4_table(stage4(dev)))
    print("\n철자 검사(5단계) 넣기 전과 뒤 (dev, unseen, 행렬 B)\n")
    print(stage5_table(stage5(dev)))
    print(f"CharSplit 문턱값(dev): {charsplit_threshold(dev)}")
    lab = Counter(split_label(labels(r)) for r in dev if r["g"] is not None and unseen(r))
    print(f"dev unseen 분해의 정답 라벨: {dict(lab)}")


def run_all() -> None:
    gl = GoldLabels()
    on = load("on", {"dev", "test"}, gl)
    off = load("off", {"dev", "test"}, gl)
    dev = [r for r in on if r["it"]["part"] == "dev"]
    test = [r for r in on if r["it"]["part"] == "test"]
    test_off = [r for r in off if r["it"]["part"] == "test"]
    RESULTS.mkdir(exist_ok=True)
    out: list[str] = []
    fixed, ranked, best = selection(dev)
    cs_t = charsplit_threshold(dev)
    rule_name = f"{name_of(DEFAULT)} · {whole_name(DEFAULT)}"

    # ── 자료 ──
    count = Counter((r["it"]["cls"], r["it"]["part"]) for r in on)
    data = {
        "items": {c: {p: count[(c, p)] for p in ("dev", "test")} for c in ("compound", "noncompound", "pseudo")},
        "unseen_compounds": {p: sum(1 for r in on if r["it"]["cls"] == "compound" and r["it"]["part"] == p and unseen(r)) for p in ("dev", "test")},
    }
    out += ["## 1. 평가 항목", "", md(["부류", "dev", "test"], [[c, v["dev"], v["test"]] for c, v in data["items"].items()]),
            "", f"실제 합성어 중 시스템의 합성어 사전에 없는 것(unseen): dev {data['unseen_compounds']['dev']}, test {data['unseen_compounds']['test']}", ""]

    # ── dev 선택 ──
    out += ["## 2. 규칙 고르기 (dev, unseen)", "", "### 근거를 하나씩 더해 보기 (문턱값은 페이지의 값)", "", selection_table(fixed), "",
            f"### 문턱값 격자 {len(ranked)}가지 중 A MCC 가 높은 10가지", "", selection_table(ranked[:10]), "",
            f"격자 1위: **{name_of(best)}**. 페이지에 적용한 값(rule.py): **{rule_name}**.", ""]

    # ── 행렬 (test) ──
    # 주 지표는 행렬 B(입력한 낱말이 정말 합성어인가)다. 2026-12-06 평가 뒤에 사용자가 정했다: 페이지의 목적이 그것이기 때문이다.
    # (그 전까지는 A 가 주 지표였고, 규칙의 문턱값도 dev 에서 A 의 MCC 로 골랐다. 수치와 규칙은 그대로다 — 결과.md 9절)
    mats = [
        {"id": "B", "subset": "unseen", "cond": "on", "primary": True, **matrix_b(test, unseen, ci=True)},
        {"id": "B", "subset": "all", "cond": "on", **matrix_b(test, ci=True)},
        {"id": "B", "subset": "all", "cond": "off", **matrix_b(test_off, ci=True)},
        {"id": "A", "subset": "unseen", "cond": "on", **matrix_a(test, unseen, ci=True)},
        {"id": "A", "subset": "all", "cond": "on", **matrix_a(test, ci=True)},
        {"id": "A", "subset": "seen", "cond": "on", **matrix_a(test, seen, ci=True)},
        {"id": "A", "subset": "all", "cond": "off", **matrix_a(test_off, ci=True)},
        {"id": "E", "subset": "unseen", "cond": "on", **matrix_e(test, unseen, ci=True)},
        {"id": "E", "subset": "all", "cond": "on", **matrix_e(test, ci=True)},
    ]
    out += ["## 3. test 결과 (95% 신뢰구간: 부트스트랩 1,000회)", "",
            md(["행렬", "범위", "사전", *HEAD[:5], "제외(불확실)", *HEAD[5:]],
               [[m["id"], m["subset"], m["cond"], *cells(m)[:5], m.get("excluded", "–"), *ci_cells(m)] for m in mats]), ""]

    # ── 비교 ──
    base_a = [{"name": n, **matrix_a(test, unseen, j)} for n, j in fixed_variants()]
    base_b = [
        {"name": "페이지의 판정", **matrix_b(test, unseen)},
        {"name": BEFORE, **matrix_b(test, unseen, lambda r: page(r, elements_only))},
        {"name": "판정 넣기 전 (분해기가 분해를 내면 모두 합성어로 봄)", **matrix_b(test, unseen, lambda r: r["v"]["status"] == "compound" and r["v"].get("route") != "scan")},
        {"name": "3단계 판정 (나눌 자리 찾기 넣기 전)", **matrix_b(test, unseen, page)},
        {"name": "4단계 판정 (철자 검사 넣기 전)", **matrix_b(test, unseen, stage4_page)},
        {"name": "5단계 판정 (사전 조회 넣기 전)", **matrix_b(test, unseen, stage5_page)},
        {"name": "빈도만 (모든 요소 zipf ≥ 3.0)", **matrix_b(test, unseen, lambda r: page(r, lambda v: all(e["z"] >= 3.0 for e in v["elements"])))},
        {"name": "CharSplit 단독 (점수 ≥ 0)", **matrix_b(test, unseen, lambda r: r["cs"]["cut"] is not None and r["cs"]["score"] >= 0)},
        {"name": f"CharSplit 단독 (점수 ≥ {cs_t}, dev 에서 정함)", **matrix_b(test, unseen, lambda r: r["cs"]["cut"] is not None and r["cs"]["score"] >= cs_t)},
        {"name": "HanTa 단독 (내용 형태소 2개 이상)", **matrix_b(test, unseen, lambda r: r["ht"]["n"] >= 2)},
        {"name": "페이지의 판정, 합성어 사전 끔", **matrix_b(test_off, unseen)},
    ]
    # 페이지의 판정 − 다른 도구: 같은 낱말에서 견준 차이
    sel_u = [r for r in test if unseen(r)]
    gold_u, mine_u = [r["it"]["cls"] == "compound" for r in sel_u], [final_page(r) for r in sel_u]
    versus = {
        "hanta": paired(gold_u, mine_u, [r["ht"]["n"] >= 2 for r in sel_u], 7),
        "charsplit": paired(gold_u, mine_u, [r["cs"]["cut"] is not None and r["cs"]["score"] >= cs_t for r in sel_u], 8),
    }
    vs_line = lambda name, v: (f"페이지 − {name}: MCC {v['mcc']['delta']:+.3f} [{v['mcc']['ci'][0]:+.3f}, {v['mcc']['ci'][1]:+.3f}] · 판정이 다른 낱말 {v['differ']}개 "  # noqa: E731
                               f"(페이지만 맞음 {v['only_a_right']}, {name}만 맞음 {v['only_b_right']})")
    out += ["## 4. 비교 (test, unseen)", "", "### 행렬 A — 같은 분해에 다른 판정 규칙", "", md(["판정 규칙", *HEAD], [[b["name"], *cells(b)] for b in base_a]),
            "", "### 행렬 B — 다른 도구", "", md(["도구", *HEAD], [[b["name"], *cells(b)] for b in base_b]), "",
            "같은 낱말에서 견준 차이 (95% 구간, 부트스트랩):", "", f"- {vs_line('HanTa 단독', versus['hanta'])}", f"- {vs_line(f'CharSplit 단독(점수 ≥ {cs_t})', versus['charsplit'])}", ""]

    # ── 입력 부류 × 페이지 판정 ──
    cross = {c: Counter(r["v"]["verdict"] for r in test if r["it"]["cls"] == c and unseen(r)) for c in ("compound", "noncompound", "pseudo")}
    reason = {c: Counter(r["v"]["reason"] for r in test if r["it"]["cls"] == c and unseen(r)) for c in cross}
    missed = [r for r in test if r["it"]["cls"] == "compound" and unseen(r) and not final_page(r)]  # 놓친 실제 합성어
    no_split = ("simplex", "derived", "unverified", "unknown")
    miss_split = Counter(r["v"]["reason"] for r in missed if r["v"]["reason"] in no_split)  # 나눌 자리를 찾지 못했다
    miss_judge = Counter(r["v"]["reason"] for r in missed if r["v"]["reason"] not in no_split)  # 판정이 막았다 (이름·외래어·파생어로 먼저 정한 것도 여기에 센다)
    out += ["## 5. 입력 부류 × 페이지 판정 (test, unseen)", "",
            md(["입력 부류", "합성어 맞음(ok)", "분해했지만 아님(bad)", "분해 없음(none)", "합계"], [[c, v["ok"], v["bad"], v["none"], sum(v.values())] for c, v in cross.items()]), "",
            md(["입력 부류", *sorted({k for v in reason.values() for k in v})], [[c, *(v[k] for k in sorted({k for v in reason.values() for k in v}))] for c, v in reason.items()]), ""]

    # ── 없는 말: 편집 종류별 ──
    edits = Counter((r["it"]["edit"], r["v"]["verdict"]) for r in test if r["it"]["cls"] == "pseudo")
    out += ["### 없는 말 — 편집 종류별", "", md(["편집", "합성어 맞음(ok) = 틀림", "분해했지만 아님", "분해 없음", "ok 비율"],
            [[e, edits[(e, "ok")], edits[(e, "bad")], edits[(e, "none")], f3(edits[(e, "ok")] / max(1, sum(edits[(e, k)] for k in ("ok", "bad", "none"))))] for e in ("sub", "swap", "del")]), ""]

    # ── 층별 (행렬 A, test, on, 전체) ──
    strata: dict[str, list[dict]] = {}
    out += ["## 6. 층별 (행렬 A, test, 전체 입력)", ""]
    for dim in bins(test[0] if test[0]["g"] else next(r for r in test if r["g"])).keys():
        keys = sorted({bins(r)[dim] for r in test if r["g"] is not None})
        strata[dim] = [{"key": k, **matrix_a(test, lambda r, k=k, dim=dim: bins(r)[dim] == k)} for k in keys]
        out += [f"### {dim}", "", md([dim, *HEAD], [[s["key"], *cells(s)] for s in strata[dim]]), ""]

    # ── 근거별 요소 (test, on) ──
    ev = Counter()
    for r in test:
        if r["g"] is None:
            continue
        for e, lab in zip(r["v"]["elements"], labels(r)):
            ev[(e["why"] or "근거 없음", lab)] += 1
    labs = ["real", "uncertain", "nonword", "notnoun"]
    out += ["## 7. 근거별 요소의 정답 라벨 (test, 전체 입력)", "", md(["근거", *labs], [[w, *(ev[(w, l)] for l in labs)] for w in ("analyzer", "compounds", "name", "corpus", "근거 없음")]), ""]

    # ── 경계 일치 (V1b) ──
    bd = Counter()
    for r in test:
        if r["it"]["cls"] != "compound" or r["g"] is None:
            continue
        mine, ref = cuts_of(r["v"]), set()
        pos = 0
        for s in r["it"]["seg"][:-1]:
            pos += len(s)
            ref.add(pos)
        kind = "알 수 없음" if mine is None else "같음" if mine == ref else "더 잘게 나눔" if ref < mine else "덜 나눔" if mine < ref else "어긋남"
        bd[("all", r["v"]["verdict"], kind)] += 1
        if unseen(r):
            bd[("unseen", r["v"]["verdict"], kind)] += 1
    kinds = ["같음", "더 잘게 나눔", "덜 나눔", "어긋남", "알 수 없음"]
    boundary = {s: {v: {k: bd[(s, v, k)] for k in kinds} for v in ("ok", "bad")} for s in ("unseen", "all")}
    out += ["## 8. 경계 일치 — 실제 합성어에서 페이지의 경계 vs 영어판 Wiktionary 의 경계 (test)", ""]
    for s, title in (("unseen", "합성어 사전에 없는 입력 (unseen)"), ("all", "전체 입력")):
        out += [f"### {title}", "", md(["페이지 판정", *kinds, "합계"], [[v, *(boundary[s][v][k] for k in kinds), sum(boundary[s][v].values())] for v in ("ok", "bad")]), ""]

    # ── 정답 정의를 바꿔 보기 ──
    sens = [
        {"name": "기본: 네 출처 중 둘 이상, 불확실은 제외", **matrix_a(test, unseen)},
        {"name": "불확실을 양성으로", **matrix_a(test, unseen, unc="pos")},
        {"name": "불확실을 음성으로", **matrix_a(test, unseen, unc="neg")},
        {"name": "독일어판 Wiktionary(W) 빼고 셋 중 둘 이상", **matrix_a(test, unseen, gd="no_W")},
        {"name": "영어판 Wiktionary(E) 빼고 셋 중 둘 이상", **matrix_a(test, unseen, gd="no_E")},
        {"name": "Hunspell 하나만 (품사 검사 없음)", **matrix_a(test, unseen, gd="H_only")},
    ]
    out += ["## 9. 정답 정의를 바꿔 보기 (행렬 A, test, unseen)", "", md(["정답 정의", *HEAD], [[s["name"], *cells(s)] for s in sens]), ""]

    # ── 오류 목록 ──
    errors = []
    for cond, rows in (("on", test), ("off", test_off)):
        for r in rows:
            v, it = r["v"], r["it"]
            if r["g"] is not None:
                lab = split_label(labels(r))
                if lab != "unc" and system(v) != (lab == "pos"):  # 행렬 A 는 분해에 대한 판정(철자 검사 전)으로 센다
                    errors.append({"matrix": "A", "kind": "FP" if system(v) else "FN", "cond": cond, "word": it["word"], "cls": it["cls"], "seen": it["seen"],
                                   "split": show_split(v), "gold": " ".join(labels(r)), "evidence": " ".join(e["why"] or "-" for e in v["elements"]), "reason": v["reason"]})
            if (v["verdict"] == "ok") != (it["cls"] == "compound"):
                errors.append({"matrix": "B", "kind": "FP" if v["verdict"] == "ok" else "FN", "cond": cond, "word": it["word"], "cls": it["cls"], "seen": it["seen"],
                               "split": show_split(v) if v["elements"] else "", "gold": it["cls"], "evidence": " ".join(e["why"] or "-" for e in v["elements"]), "reason": v["reason"]})
    with (RESULTS / "errors.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(errors[0].keys()))
        w.writeheader()
        w.writerows(errors)
    rng = random.Random(SEED)
    examples = {}
    for kind in ("FP", "FN"):
        pool = sorted((e for e in errors if e["matrix"] == "A" and e["cond"] == "on" and not e["seen"] and e["kind"] == kind), key=lambda e: e["word"])
        examples[kind.lower()] = [{k: e[k] for k in ("word", "cls", "split", "gold", "evidence", "reason")} for e in rng.sample(pool, min(12, len(pool)))]
    out += ["## 10. 오류 목록", "", f"`results/errors.csv` 에 {len(errors)}줄 (행렬 A·B, 사전 켬·끔, test).", ""]

    # ── 합성어가 아닌 낱말인데 '합성어 맞음'을 받은 것: 조각이 실제 단어이기만 하면 통과하는 판정의 한계 (행렬 B 의 FP) ──
    pool = sorted((e for e in errors if e["matrix"] == "B" and e["cond"] == "on" and not e["seen"] and e["kind"] == "FP" and e["cls"] == "noncompound"), key=lambda e: e["word"])
    examples["noncompound_ok"] = [{k: e[k] for k in ("word", "cls", "split", "gold", "evidence", "reason")} for e in random.Random(SEED + 1).sample(pool, min(12, len(pool)))]
    # 화면의 요약 문장에 드는 예: 누가 봐도 합성어가 아닌 낱말. 이번 실행에서 실제로 '합성어 맞음'을 받은 것만 남긴다 (규칙을 고쳐 걸러지면 문장에서도 빠진다)
    by_word = {e["word"]: e for e in pool}
    examples["plain_ok_named"] = [{k: by_word[w][k] for k in ("word", "cls", "split", "gold", "evidence", "reason")} for w in PLAIN_NAMED if w in by_word]
    out += ["## 11. 합성어가 아닌 낱말인데 '합성어 맞음'을 받은 것 (test, unseen)", "",
            f"{len(pool)}건 (합성어가 아닌 낱말 {sum(cross['noncompound'].values())}건 중). 조각이 모두 실제 단어로 읽히고 낱말 전체 검사에도 걸리지 않으면 판정은 통과시킨다. 무작위 {len(examples['noncompound_ok'])}건:", "",
            md(["낱말", "페이지의 분해", "근거"], [[e["word"], e["split"], e["evidence"]] for e in examples["noncompound_ok"]]), ""]

    # ── 행렬 B 의 틀린 예 (화면의 평가 패널이 보여 준다) ──
    for kind, key, seed in (("FP", "b_fp", 2), ("FN", "b_fn", 3)):
        pool = sorted((e for e in errors if e["matrix"] == "B" and e["cond"] == "on" and not e["seen"] and e["kind"] == kind), key=lambda e: e["word"])
        examples[key] = [{k: e[k] for k in ("word", "cls", "split", "gold", "evidence", "reason")} for e in random.Random(SEED + seed).sample(pool, min(12, len(pool)))]
    out += ["## 12. 행렬 B 의 틀린 예 (test, unseen, 무작위)", "",
            "### 합성어가 아닌데 '합성어 맞음'을 받은 것 (FP)", "", md(["낱말", "부류", "페이지의 분해", "근거"], [[e["word"], e["cls"], e["split"], e["evidence"]] for e in examples["b_fp"]]), "",
            "### 실제 합성어인데 '합성어 맞음'을 받지 못한 것 (FN)", "", md(["낱말", "까닭(reason)", "페이지의 분해", "근거"], [[e["word"], e["reason"], e["split"] or "–", e["evidence"] or "–"] for e in examples["b_fn"]]), ""]

    # ── 낱말 전체 검사 (2단계): 넣기 전과 뒤를 같은 낱말에서 견준다 ──
    s2 = {"test": stage2(test), "dev": stage2(dev)}
    cut_pool = sorted((r for r in test if unseen(r) and page(r, elements_only) and not page(r, whole_only)), key=lambda r: r["it"]["word"])
    as_example = lambda r: {"word": r["it"]["word"], "cls": r["it"]["cls"], "split": show_split(r["v"]), "gold": r["it"]["cls"],  # noqa: E731
                            "evidence": " ".join(e["why"] or "-" for e in r["v"]["elements"]), "reason": "short"}
    for key, want, seed in (("whole_cut", False, 4), ("whole_lost", True, 5)):
        pool = [r for r in cut_pool if (r["it"]["cls"] == "compound") == want]
        examples[key] = [as_example(r) for r in random.Random(SEED + seed).sample(pool, min(12, len(pool)))]
    # 요약 문장에 드는 예: 1단계에서 통과하던, 누가 봐도 합성어가 아닌 낱말 가운데 이제 걸러지는 것
    by_cut = {r["it"]["word"]: r for r in cut_pool if r["it"]["cls"] == "noncompound"}
    examples["plain_cut_named"] = [as_example(by_cut[w]) for w in PLAIN_NAMED if w in by_cut]
    out += ["## 13. 낱말 전체 검사 (2단계) — 넣기 전과 뒤 (행렬 B, unseen)", "",
            f"{whole_name(DEFAULT)}. 조건과 문턱값은 dev 에서 골랐다(select_whole.py).", "",
            "### test", "", stage2_table(s2["test"]), "", "### dev (규칙을 고른 묶음)", "", stage2_table(s2["dev"]), "",
            "### 새로 걸러진 비합성어 (test, 무작위)", "", md(["낱말", "부류", "페이지의 분해", "걸린 검사"], [[e["word"], e["cls"], e["split"], e["reason"]] for e in examples["whole_cut"]]), "",
            "### 새로 막힌 실제 합성어 (test, 무작위)", "", md(["낱말", "페이지의 분해", "걸린 검사"], [[e["word"], e["split"], e["reason"]] for e in examples["whole_lost"]]), ""]

    # ── 파생어·고유명사 검사 (3단계): 넣기 전과 뒤를 같은 낱말에서 견준다 ──
    s3 = {"test": stage3(test), "dev": stage3(dev)}
    out += ["## 14. 파생어·고유명사 검사 (3단계) — 넣기 전과 뒤 (행렬 B, unseen)", "",
            "분리·비분리 전철이나 접미사를 떼면 별도의 단어 한 개가 남는 낱말은 파생어로, 분석기가 이름으로 아는 낱말은 고유명사로 보아 '합성어 아님'으로 정한다 (사용자가 정한 기준, rule.derived_reason).", "",
            "### test", "", stage3_table(s3["test"]), "", "### dev", "", stage3_table(s3["dev"]), "",
            "### 새로 거른 비합성어 (test, 무작위)", "", md(["낱말", "부류", "걸린 검사", "근거"], [[e["word"], e["cls"], e["reason"], e["detail"]] for e in s3["test"]["examples"]["fixed"]]), "",
            "### 새로 막은 실제 합성어 (test, 무작위)", "", md(["낱말", "걸린 검사", "근거"], [[e["word"], e["reason"], e["detail"]] for e in s3["test"]["examples"]["lost"]]), ""]

    # ── 나눌 자리 찾기 (4단계): 넣기 전과 뒤를 같은 낱말에서 견준다 ──
    s4 = {"test": stage4(test), "dev": stage4(dev)}
    out += ["## 15. 나눌 자리 찾기 (4단계) — 넣기 전과 뒤 (행렬 B, unseen)", "",
            "분해기가 나눌 자리를 못 찾은 낱말(단순어 · 미확인 · 말뭉치에 없음)을 가를 수 있는 모든 자리에서 시도해, 조각이 모두 실제 단어이고 핵어가 명사이며 짧은 조각 검사를 통과하는 분해가 있으면 합성어로 본다 (verify/scan.py). 설정값은 dev 에서 골랐다.", "",
            "### test", "", stage4_table(s4["test"]), "", "### dev (설정을 고른 묶음)", "", stage4_table(s4["dev"]), "",
            "### 새로 '합성어 맞음'이 된 실제 합성어 (test, 무작위)", "", md(["낱말", "분해", "근거"], [[e["word"], e["split"], e["evidence"]] for e in s4["test"]["examples"]["tp"]]), "",
            f"### 새로 '합성어 맞음'이 된 합성어 아닌 낱말·없는 말 (test, 전부 {s4['test']['examples']['fp_all']}개)", "", md(["낱말", "부류", "분해", "근거"], [[e["word"], e["cls"], e["split"], e["evidence"]] for e in s4["test"]["examples"]["fp"]]), ""]

    # ── 철자 검사 (5단계): 넣기 전과 뒤를 같은 낱말에서 견준다 ──
    s5 = {"test": stage5(test), "dev": stage5(dev)}
    t5 = s5["test"]["examples"]
    near_cell = lambda e: f"{e['near']} ({e['near_z']})" if e["near"] else "–"  # noqa: E731
    out += ["## 16. 철자 검사 (5단계) — 넣기 전과 뒤 (행렬 B, unseen)", "",
            "'합성어 맞음'이 될 낱말이 말뭉치에도 합성어 사전에도 없고, 글자 하나만 고치면(바꾸기 · 빼기 · 넣기 · 자리 바꾸기) 말뭉치에 있는 낱말이 되면 오타로 보고 '합성어 맞음'을 주지 않는다 "
            "(사용자가 정한 기준, rule.typo_reason · verify/typo.py). 끝 글자를 빼거나 붙여 닿는 이웃은 어미만 다른 꼴(굴절형)이 아닐 때만 센다. 문턱과 적용할 길은 dev 에서 골랐다(select_typo.py).", "",
            "### test", "", stage5_table(s5["test"]), "", "### dev (설정을 고른 묶음)", "", stage5_table(s5["dev"]), "",
            f"### 새로 막은 실제 합성어 (test, 전부 {len(t5['lost'])}개)", "", md(["낱말", "분해", "글자 하나만 다른 말뭉치 낱말 (빈도 지수)", "편집"], [[e["word"], e["split"], near_cell(e), e["edit"]] for e in t5["lost"]]), "",
            f"### 새로 거른 합성어 아닌 낱말 (test, 전부 {len(t5['real'])}개)", "", md(["낱말", "분해", "글자 하나만 다른 말뭉치 낱말 (빈도 지수)", "편집"], [[e["word"], e["split"], near_cell(e), e["edit"]] for e in t5["real"]]), "",
            "### 새로 거른 없는 말 (test, 무작위)", "", md(["낱말", "분해", "글자 하나만 다른 말뭉치 낱말 (빈도 지수)", "편집"], [[e["word"], e["split"], near_cell(e), e["edit"]] for e in t5["made"]]), "",
            "### 철자 검사를 넣고도 '합성어 맞음'인 없는 말 (test, 무작위)", "", md(["낱말", "분해", "분해가 나온 길", "화면의 안내"], [[e["word"], e["split"], e["route"], e["hint"] or "–"] for e in t5["left"]]), ""]

    # ── 사전 조회 (6단계): 넣기 전과 뒤를 같은 낱말에서 견준다 ──
    s6 = {"test": stage6(test), "dev": stage6(dev)}
    t6 = s6["test"]["examples"]
    out += ["## 17. 사전 조회 (6단계) — 넣기 전과 뒤 (행렬 B, unseen)", "",
            "낱말이 독일어판 Wiktionary 의 표제어(또는 그 격 · 수 굴절형)이면 사전이 적어 둔 두 가지를 더 본다 (rule.lookup_reason · verify/wikt.py). "
            "① 어원란이 차용어(entlehnt · Lehnwort …)라고 적었으면 '합성어 아님'(외래어). ② 나눈 자리가 사전의 음절 경계가 아니면 음절 경계에서만 다시 나눠 보고, 그래도 통과하는 분해가 없으면 '합성어 아님'. "
            "합성어 사전에 통째로 있는 낱말에는 걸지 않는다. 어느 표지를 쓸지는 dev 에서 골랐다(select_lookup.py). 정답을 만드는 데 쓴 칸(morph_type · 표제어 목록)은 읽지 않지만, 같은 사전에서 온 정보이고 표제어에만 작동한다.", "",
            "### test", "", stage6_table(s6["test"]), "", "### dev (설정을 고른 묶음)", "", stage6_table(s6["dev"]), "",
            f"### 새로 막은 실제 합성어 (test, 전부 {len(t6['lost'])}개)", "", md(["낱말", "분해", "걸린 까닭", "사전의 음절 나눔"], [[e["word"], e["split"], LOOKUP_LABEL[e["reason"]], e["syll"] or "–"] for e in t6["lost"]]), "",
            f"### 새로 거른 합성어 아닌 낱말 · 없는 말 (test, 전부 {len(t6['real'])}개)", "", md(["낱말", "부류", "분해", "걸린 까닭", "사전의 음절 나눔"], [[e["word"], e["cls"], e["split"], LOOKUP_LABEL[e["reason"]], e["syll"] or "–"] for e in t6["real"]]), "",
            f"### 음절 경계에서 다시 나눈 낱말 (test, 전부 {len(t6['resplit'])}개)", "", md(["낱말", "부류", "처음 분해", "다시 나눈 분해", "사전의 음절 나눔"], [[e["word"], e["cls"], e["before"], e["after"], e["syll"]] for e in t6["resplit"]]), "",
            "### 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말 (test, 무작위)", "", md(["낱말", "분해", "분해가 나온 길", "사전 표제어인가"], [[e["word"], e["split"], e["route"], "예" if e["listed"] else "아니오"] for e in t6["left"]]), ""]

    # ── 정답 점검용 표본 ──
    # 1단계에서 뽑아 AI 가 점검한 100건(결과.md)과 같은 표본이 나오게 한다. 그때는 위의 rng 가 행렬 A 의 틀린 예를 두 번 뽑은 뒤에 이 표본을 뽑았다.
    # 낱말 전체 검사를 넣으면 그 틀린 예의 수가 달라져 rng 의 상태가 바뀌므로, 요소 검사만 했을 때의 수로 같은 만큼 미리 돌린다.
    rng = random.Random(SEED)
    for kind in (True, False):  # 잘못 통과(FP), 잘못 막음(FN)
        n_err = sum(1 for r in test if r["g"] is not None and unseen(r) and split_label(labels(r)) == ("neg" if kind else "pos") and elements_only(r["v"]) == kind)
        rng.sample(range(n_err), min(12, n_err))
    pool = [r for r in test if r["g"] is not None and unseen(r)]
    neg = [r for r in pool if split_label(labels(r)) == "neg"]
    pos = [r for r in pool if split_label(labels(r)) == "pos"]
    with (RESULTS / "audit_sample.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gold", "word", "cls", "split", "labels", "accepted_by"])
        for lab, group, k in (("neg", neg, 50), ("pos", pos, 50)):
            for r in rng.sample(group, min(k, len(group))):
                w.writerow([lab, r["it"]["word"], r["it"]["cls"], show_split(r["v"]), " ".join(labels(r)), " | ".join("".join(s for s in SOURCES if g["via"][s]) or "-" for g in r["g"])])

    (RESULTS / "tables.md").write_text("# 평가 표 (run_eval.py 가 만든 것 — 손으로 고치지 않는다)\n\n" + "\n".join(out), encoding="utf-8")
    summary = {
        "generated": date.today().isoformat(),
        "rule": {"params": DEFAULT, "name": rule_name, "selected_on_dev": name_of(best)},
        "data": data,
        "matrices": mats,
        "baselines": {"A": base_a, "B": base_b},
        "versus": versus,  # 페이지의 판정 − 다른 도구 (행렬 B, test, unseen): 지표별 차이와 95% 구간
        "cross": {c: {k: v[k] for k in ("ok", "bad", "none")} for c, v in cross.items()},
        # 판정의 까닭(reason)별 입력 부류 (test, unseen). 화면의 배지 셋 — 합성어 맞음(ok) · 합성어 아님(element·head·simplex·derived) · 확인하지 못함(unknown·unverified·typo) — 이 얼마나 맞았는지 여기서 센다
        "reasons": {c: dict(sorted(v.items())) for c, v in reason.items()},
        "misses": {"split": sum(miss_split.values()), "judge": sum(miss_judge.values()),
                   "whole": sum(n for k, n in reason["compound"].items() if k in WHOLE_REASONS),
                   "split_by": dict(sorted(miss_split.items())), "judge_by": dict(sorted(miss_judge.items()))},
        # 낱말 전체 검사(2단계)를 넣기 전과 뒤: 같은 낱말에서 견준 것 (test 가 보고용, dev 는 규칙을 고른 묶음)
        "stage2": {"rule": whole_name(DEFAULT), "params": {k: DEFAULT[k] for k in ("len_short", "k_short", "kk")}, **s2},
        "stage3": {"params": {k: DEFAULT[k] for k in ("proper", "prefix", "suffix", "lexicon_wins")}, **s3},
        "stage4": {"params": STAGE4_PARAMS, **s4},
        # 철자 검사(5단계)를 넣기 전과 뒤: before = 4단계 판정, after = 지금의 판정
        "stage5": {"params": {k: DEFAULT[k] for k in ("typo_z", "typo_routes", "typo_tail", "hint_z")}, **s5},
        # 사전 조회(6단계)를 넣기 전과 뒤: before = 5단계 판정, after = 지금의 판정
        "stage6": {"params": {k: DEFAULT[k] for k in ("loan", "syllable")}, **s6},
        "boundary": boundary["unseen"],
        "boundary_all": boundary["all"],
        "sensitivity": sens,
        "strata": strata,
        "examples": examples,
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    run_dev() if sys.argv[1:] == ["dev"] else run_all()
