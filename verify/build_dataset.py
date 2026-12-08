"""평가 항목 만들기 → verify/data/eval_items.jsonl  (사람 라벨링 없이, 외부 자료만으로)

세 부류의 입력 낱말:
  compound     실제 합성어 (CompoundPiece 의 독일어 positive: 영어판 Wiktionary 가 합성어로 표시하고 구성요소를 적은 낱말). 정답 경계가 있다.
  noncompound  합성어가 아닌 실제 낱말 (CompoundPiece 의 negative 중, 독일어판 Wiktionary 도 합성어로 보지 않고 독립 사전이 실제 단어로 받는 것)
  pseudo       없는 말: 실제 합성어의 한 요소에 글자 하나를 바꾸기·빼기·자리 바꾸기 해서, 그 조각도 낱말 전체도 어느 독립 사전에 없고
               다른 경계로 나눠도 사전의 낱말들로 읽히지 않게 만든 것

메인 화면이 명사만 진단하므로 대문자로 시작하는 낱말만 쓴다.
dev / test 는 핵어(마지막 구성요소) 단위로 나눈다: 같은 핵어가 양쪽에 걸치지 않게.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/build_dataset.py
"""

from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from gold import DATA, ROOT, WORD_RE, Gold, read_compoundpiece  # noqa: E402

OUT = DATA / "eval_items.jsonl"
SEED = 20261206
DEV_SHARE = 0.3
N_PSEUDO = 6000
VOWELS = "aeiouäöü"
CONSONANTS = "bcdfghjklmnpqrstvwxyzß"


def part_of(head: str) -> str:
    """핵어 → dev | test (해시라서 실행마다 같다)."""
    h = int.from_bytes(hashlib.md5(head.lower().encode("utf-8")).digest()[:4], "big") / 2**32
    return "dev" if h < DEV_SHARE else "test"


def dewikt_compounds() -> set[str]:
    """독일어판 Wiktionary 가 합성어로 본 낱말(소문자): parquet 의 morph_type 과 거기서 만든 합성어 표. negative 의 라벨 잡음을 걷어내는 데만 쓴다."""
    import pyarrow.parquet as pq

    t = pq.read_table(ROOT / "nlp" / "data" / "de.parquet", columns=["word", "morph_type"])
    out = {w.lower() for w, m in zip(t.column("word").to_pylist(), t.column("morph_type").to_pylist()) if m == "compound"}
    con = sqlite3.connect(ROOT / "nlp" / "lexicon.sqlite")
    out |= {w.lower() for (w,) in con.execute("SELECT word FROM compound")}
    return out


def lexicon_words() -> set[str]:
    con = sqlite3.connect(ROOT / "nlp" / "lexicon.sqlite")
    return {w.lower() for (w,) in con.execute("SELECT word FROM compound")}


def corrupt(part: str, rng: random.Random) -> tuple[str, str]:
    """요소 하나에 편집 한 번. (바뀐 요소, 편집 종류)"""
    i = rng.randrange(len(part))
    op = rng.choice(["sub", "sub", "swap", "del"])
    if op == "sub":
        c = part[i].lower()
        pool = VOWELS if c in VOWELS else CONSONANTS
        new = rng.choice([x for x in pool if x != c])
        new = new.upper() if part[i].isupper() and new != "ß" else new
        return part[:i] + new + part[i + 1 :], "sub"
    if op == "swap" and i + 1 < len(part) and part[i].lower() != part[i + 1].lower():
        a, b = part[i], part[i + 1]
        if a.isupper():  # 첫 글자의 대문자는 자리에 둔다
            a, b = b.upper(), a.lower()
        else:
            a, b = b, a
        return part[:i] + a + b + part[i + 2 :], "swap"
    if len(part) > 4 and i > 0:
        return part[:i] + part[i + 1 :], "del"
    return part, "none"


def main() -> None:
    rng = random.Random(SEED)
    gold = Gold()
    rows = read_compoundpiece()
    seen = lexicon_words()
    de_compounds = dewikt_compounds()
    items: list[dict] = []

    # ── compound ──
    positives = []
    for r in rows:
        w = r["word"]
        if r["type"] != "positive" or not WORD_RE.match(w) or not w[:1].isupper() or len(w) > 40:
            continue
        seg = r["segmentation"].split("-")
        if len(seg) < 2 or "".join(seg).lower() != w.lower() or any(len(s) < 2 for s in seg):
            continue
        positives.append((w, seg, r["norm"].split("-")))
    positives = sorted({p[0]: p for p in positives}.values())
    for w, seg, norm in positives:
        items.append({"word": w, "cls": "compound", "seg": seg, "norm": norm, "head": seg[-1].lower(), "seen": w.lower() in seen})

    # ── noncompound ──
    n_noise = 0
    for w in sorted({r["word"] for r in rows if r["type"] == "negative"}):
        if not WORD_RE.match(w) or not w[:1].isupper() or len(w) < 4 or len(w) > 40:
            continue
        if w.lower() in de_compounds:  # 영어판은 합성어 표시를 안 했지만 독일어판은 합성어로 본다 → 라벨 잡음이라 뺀다
            n_noise += 1
            continue
        v = gold.votes(w.lower())
        if not (v["H"] or v["W"]):  # 영어판 Wiktionary 말고도 하나는 실제 단어로 받아야 한다
            continue
        items.append({"word": w, "cls": "noncompound", "seg": [w], "norm": [w], "head": w.lower(), "seen": False})

    # ── pseudo ──
    pool = positives[:]
    rng.shuffle(pool)
    made = 0
    for w, seg, _norm in pool:
        if made >= N_PSEUDO:
            break
        idxs = [i for i, s in enumerate(seg) if len(s) >= 4]
        if not idxs:
            continue
        for _ in range(12):
            i = rng.choice(idxs)
            src = w[sum(len(s) for s in seg[:i]) :][: len(seg[i])]  # 낱말의 대소문자 그대로
            new, op = corrupt(src, rng)
            if op == "none" or new.lower() == src.lower():
                continue
            final = i == len(seg) - 1
            if any(gold.element(new, final)["via"].values()):  # 바뀐 조각이 어느 사전에든 있으면 버린다
                continue
            word = w[: sum(len(s) for s in seg[:i])] + new + w[sum(len(s) for s in seg[: i + 1]) :]
            if gold.word_votes(word) > 0:  # 낱말 전체도 어느 사전에도 없어야 한다 (Hunspell 은 합성 규칙으로 다른 분해도 따져 본다)
                continue
            if gold.segmentable(word):  # 다른 경계로 나누면 사전의 낱말들로 읽히는 것(Schiffsdeck → Schiffspeck = Schiff + Speck)은 '없는 말'이 아니다
                continue
            new_seg = [s if k != i else new for k, s in enumerate(seg)]
            items.append({"word": word, "cls": "pseudo", "seg": new_seg, "norm": [], "head": seg[-1].lower(), "seen": False, "from": w, "edit": op, "edited": i})
            made += 1
            break

    seen_words: set[str] = set()
    out: list[dict] = []
    for it in items:
        if it["word"].lower() in seen_words:
            continue
        seen_words.add(it["word"].lower())
        it["part"] = part_of(it["head"])
        it["id"] = len(out)
        out.append(it)
    with OUT.open("w", encoding="utf-8") as f:
        for it in out:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")

    def count(**kw: object) -> int:
        return sum(1 for it in out if all(it.get(k) == v for k, v in kw.items()))

    print(f"{OUT.name}: {len(out)}개")
    for cls in ("compound", "noncompound", "pseudo"):
        print(f"  {cls:<12} dev {count(cls=cls, part='dev'):>6}  test {count(cls=cls, part='test'):>6}")
    print(f"  compound 중 시스템 사전에 없는 것(unseen): dev {count(cls='compound', part='dev', seen=False)}  test {count(cls='compound', part='test', seen=False)}")
    print(f"  negative 에서 독일어판이 합성어로 봐서 뺀 것: {n_noise}")


if __name__ == "__main__":
    main()
