"""M1: 후보 걸러내기·기본형 복원에 어떤 분석기를 쓸지 정답(m1_labels.csv)과 비교한다.

세 가지 신호를 같은 후보에 돌린다.
  H  HanTa            : 품사(보통명사 NN 인가) + 합성어 분해(첫/마지막 요소가 시드인가) + 기본형
  D  형태소 사전      : german-morph-dictionaries(DEMorphy 의 사전 데이터)에서 보통명사 기본형을 찾고,
                        기본형이 '시드 + (연결요소) + 실제 명사'(앞) / '실제 명사 + 시드'(뒤) 모양인지 확인
  L  기존 분해        : 이 저장소의 decompose_de (Wiktionary 합성어 사전 + HanTa/CharSplit 규칙)
양성(정답이 C 또는 D)을 찾아내는 정밀도·재현율과, 찾은 것의 기본형 정확도를 낸다.

실행(저장소 루트에서):
  nlp/.venv/Scripts/python tree/eval/m1_compare.py <m1-out 폴더: forms.json, noun_lemmas.txt>
"""

import csv
import json
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "nlp"))  # 기존 nlp 모듈을 읽기 전용으로 가져온다

from german import _tagger, cap, decompose_de, zipf  # noqa: E402

FUGEN = ["", "n", "en", "s", "es", "e", "er", "ns", "ens"]
TAIL_ENDINGS = ["", "e", "en", "s", "es", "n"]


def load_dict(out_dir: Path) -> tuple[dict[str, list[list[str]]], set[str]]:
    forms = json.loads((out_dir / "forms.json").read_text(encoding="utf-8"))
    nouns = set((out_dir / "noun_lemmas.txt").read_text(encoding="utf-8").split("\n"))
    return forms, nouns


# ───────────── H: HanTa ─────────────
def tool_h(seed: str, side: str, form: str) -> tuple[bool, str]:
    word = cap(form)
    try:
        lemma, tag = _tagger.analyze(word, taglevel=1)
        parts = _tagger.analyze(word, taglevel=3)[1]
    except Exception:  # noqa: BLE001
        return False, ""
    if not tag.startswith("NN"):
        return False, lemma
    content = [l for l, p in parts if not p.startswith(("FUGE", "SUF"))]
    if len(content) < 2:
        return False, lemma
    edge = content[0] if side == "head" else content[-1]
    return edge.lower() == seed.lower(), lemma


def tool_hplus(seed: str, side: str, form: str, nouns: set[str]) -> bool:
    """H + 나머지 요소 검증: 시드 말고 다른 요소들이 실제 단어(사전의 명사이거나 빈도가 충분)여야 한다.
    (HanTa 가 Regeneration 을 Regen + eration 으로 쪼개는 우연한 일치를 거른다)"""
    word = cap(form)
    try:
        if not _tagger.analyze(word, taglevel=1)[1].startswith("NN"):
            return False
        parts = _tagger.analyze(word, taglevel=3)[1]
    except Exception:  # noqa: BLE001
        return False
    content = [l for l, p in parts if not p.startswith(("FUGE", "SUF"))]
    if len(content) < 2:
        return False
    edge, others = (content[0], content[1:]) if side == "head" else (content[-1], content[:-1])
    if edge.lower() != seed.lower():
        return False
    return all(cap(o) in nouns or zipf(o) >= 3.0 for o in others)


# ───────────── D: 형태소 사전 ─────────────
def pick_lemma(analyses: list[list[str]]) -> str:
    """보통명사(NN) 분석의 기본형 중 하나를 고른다. 사전에는 '굴절형을 기본형으로 잘못 적은' 잡음이 있어서
    (Sonnenstrahlen ← Sonnenstrahl), 다른 후보 + 어미 꼴인 긴 기본형은 버리고 가장 많이 나온 것을 고른다."""
    counts: dict[str, int] = {}
    for lemma, tag in analyses:
        if tag.startswith("NN,"):
            counts[lemma] = counts.get(lemma, 0) + 1
    if not counts:
        return ""
    keep = [l for l in counts if not any(o != l and l.startswith(o) and len(l) - len(o) <= 2 for o in counts)]
    return max(keep, key=lambda l: (counts[l], -len(l)))


def valid_noun(rest: str, nouns: set[str], depth: int = 0) -> bool:
    """rest 가 실제 명사이거나, (연결요소 + 명사)로 더 쪼개지는 합성어인가."""
    if len(rest) < 3:
        return False
    if cap(rest) in nouns:
        return True
    if depth >= 2:
        return False
    for i in range(3, len(rest) - 2):
        left, right = rest[:i], rest[i:]
        if any(left[: len(left) - len(f)] and left.endswith(f) and cap(left[: len(left) - len(f)]) in nouns for f in FUGEN if len(left) - len(f) >= 3) and valid_noun(right, nouns, depth + 1):
            return True
    return False


def tool_d(seed: str, side: str, form: str, forms: dict, nouns: set[str]) -> tuple[bool, str]:
    lemma = pick_lemma(forms.get(cap(form), []))
    if not lemma:
        return False, ""
    low, s = lemma.lower(), seed.lower()
    if side == "head":
        if not low.startswith(s):
            return False, lemma
        rest = low[len(s):]
        return any(valid_noun(rest[len(f):], nouns) for f in FUGEN if rest.startswith(f)), lemma
    if not low.endswith(s):
        return False, lemma
    front = low[: len(low) - len(s)]
    return any(len(front) - len(f) >= 3 and (cap(front[: len(front) - len(f)]) in nouns) for f in FUGEN if front.endswith(f) or f == ""), lemma


# ───────────── L: 기존 분해 ─────────────
def tool_l(seed: str, side: str, form: str) -> tuple[bool, str]:
    units, _ = decompose_de(cap(form))
    if len(units) < 2:
        return False, ""
    s = seed.lower()
    if side == "head":
        return units[0].text.lower() == s, ""
    return units[-1].text.lower() in {s + e for e in TAIL_ENDINGS}, ""


# ───────────── 평가 ─────────────
def prf(rows: list[dict], key: str) -> tuple[int, int, int, int]:
    tp = sum(1 for r in rows if r["gold"] and r[key])
    fp = sum(1 for r in rows if not r["gold"] and r[key])
    fn = sum(1 for r in rows if r["gold"] and not r[key])
    tn = sum(1 for r in rows if not r["gold"] and not r[key])
    return tp, fp, fn, tn


def main(out_dir: str) -> None:
    forms, nouns = load_dict(Path(out_dir))
    labels = list(csv.DictReader((HERE / "m1_labels.csv").open(encoding="utf-8")))
    rows = []
    for r in labels:
        if r["label"] == "?":
            continue
        seed, side, form = r["seed"], r["side"], r["form"]
        h, hl = tool_h(seed, side, form)
        d, dl = tool_d(seed, side, form, forms, nouns)
        l, _ = tool_l(seed, side, form)
        hp = tool_hplus(seed, side, form, nouns)
        # Ll: HanTa 가 먼저 기본형으로 되돌린 말(Regengüsse → Regenguss)을 기존 분해에 넣는다
        ll, _ = tool_l(seed, side, hl) if hl and hl.lower() != form.lower() else tool_l(seed, side, form)
        rows.append({**r, "gold": r["label"] in ("C", "D"), "H": h, "H+": hp, "Ll": ll, "D": d, "L": l, "H_lemma": hl, "D_lemma": dl})
    for r in rows:
        r["H&D"] = r["H"] and r["D"]
        r["L&D"] = r["L"] and r["D"]
        r["H&L"] = r["H"] and r["L"]
        r["2of3"] = (r["H"] + r["D"] + r["L"]) >= 2
        r["H|D|L"] = r["H"] or r["D"] or r["L"]
        r["H&Ll"] = r["H"] and r["Ll"]
        r["H+&L"] = r["H+"] and r["L"]
        r["H+|L"] = r["H+"] or r["L"]

    pos, neg = sum(r["gold"] for r in rows), sum(not r["gold"] for r in rows)
    print(f"평가 대상 {len(rows)}개 (양성 {pos}, 음성 {neg}; 애매한 3개 제외)\n")
    print(f"{'도구':<8}{'정밀도':>8}{'재현율':>8}{'F1':>7}   TP  FP  FN  TN")
    for key in ["H", "H+", "D", "L", "Ll", "H&D", "L&D", "H&L", "H&Ll", "H+&L", "H+|L", "2of3", "H|D|L"]:
        tp, fp, fn, tn = prf(rows, key)
        p = tp / (tp + fp) if tp + fp else 0
        rc = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * p * rc / (p + rc) if p + rc else 0
        print(f"{key:<8}{p:>8.2f}{rc:>8.2f}{f1:>7.2f}   {tp:>2}  {fp:>2}  {fn:>2}  {tn:>2}")

    # 트리는 한 단계씩 펼치므로, 더 깊은 후손(D)은 다음 단계에서 찾는다. 그래서 '바로 아래 단계(C)'만의 재현율이 실제로 중요하다
    c_rows = [r for r in rows if r["label"] == "C"]
    print(f"\n바로 아래 단계(C) {len(c_rows)}개만의 재현율:", {k: f"{sum(r[k] for r in c_rows)}/{len(c_rows)}" for k in ["H", "H+", "D", "L", "Ll", "H&L", "H&Ll"]})

    print("\n기본형 정확도 (정답이 양성이고 도구가 기본형을 낸 것 중)")
    for key in ["H_lemma", "D_lemma"]:
        cand = [r for r in rows if r["gold"] and r[key]]
        ok = sum(1 for r in cand if r[key] == r["lemma"])
        print(f"  {key[0]}: {ok}/{len(cand)} = {ok / len(cand):.2f}" if cand else f"  {key[0]}: 없음")
        print("     틀린 것:", [(r["form"], r[key], r["lemma"]) for r in cand if r[key] != r["lemma"]])
    cand = [r for r in rows if r["gold"]]
    both = sum(1 for r in cand if (r["D_lemma"] or r["H_lemma"]) == r["lemma"])
    print(f"  D 우선, 없으면 H: {both}/{len(cand)} = {both / len(cand):.2f}")

    with (HERE / "m1_predictions.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "side", "form", "label", "gold_lemma", "H", "H+", "D", "L", "H_lemma", "D_lemma"])
        for r in rows:
            w.writerow([r["seed"], r["side"], r["form"], r["label"], r["lemma"], int(r["H"]), int(r["H+"]), int(r["D"]), int(r["L"]), r["H_lemma"], r["D_lemma"]])

    print("\n── 틀린 판정 (도구별) ──")
    for key in ["H", "Ll", "H&Ll"]:
        fp = [r["form"] for r in rows if not r["gold"] and r[key]]
        fn = [f"{r['form']}({r['label']})" for r in rows if r["gold"] and not r[key]]
        print(f"[{key}] 잘못 포함(FP) {len(fp)}: {fp}")
        print(f"[{key}] 놓침(FN) {len(fn)}: {fn}")


if __name__ == "__main__":
    main(sys.argv[1])
