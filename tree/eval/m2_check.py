"""M2: 만든 인덱스(tree.sqlite)를 M1 정답(m1_labels.csv)으로 검증한다.

각 라벨 행은 (시드, 쪽, 굴절형, 정답 라벨, 정답 기본형) 이다. 인덱스에서 시드의 바로 아래 단계(depth 1)와 두 단계(depth 2)를 열어 본다.
  C(바로 아래 단계)  → 정답 기본형이 depth 1 에 있어야 한다
  D(더 깊은 후손)    → depth 2 안에 있어야 한다
  N(해당 없음)       → 그 형태의 기본형이 depth 1 에 있으면 오탐

실행: nlp/.venv/Scripts/python tree/eval/m2_check.py [tree.sqlite 경로]
"""

import csv
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_index import hanta_lemma  # noqa: E402

HERE = Path(__file__).parent
DB = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "tree.sqlite"


def is_noun_node(con: sqlite3.Connection, key: str) -> bool:
    row = con.execute("select noun from node where key = ?", (key,)).fetchone()
    return bool(row and row[0])


def children(con: sqlite3.Connection, parent: str, side: str) -> dict[str, tuple[str, str]]:
    """parent 의 한 단계 아래 → {child 키: (출처, via)}"""
    rows = con.execute("select child, source, via from edge where parent = ? and side = ?", (parent.lower(), side)).fetchall()
    return {c: (s, v) for c, s, v in rows}


def main() -> None:
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    labels = [r for r in csv.DictReader((HERE / "m1_labels.csv").open(encoding="utf-8")) if r["label"] != "?"]
    stats = {"C": [0, 0], "D": [0, 0]}
    misses, fps, via_src = [], [], {"wiktionary": 0, "corpus": 0}
    level1_cache: dict[tuple[str, str], dict] = {}

    def level1(seed: str, side: str) -> dict:
        return level1_cache.setdefault((seed, side), children(con, seed, side))

    for r in labels:
        seed, side, label, lemma = r["seed"], r["side"], r["label"], r["lemma"].lower()
        d1 = level1(seed, side)
        if label == "C":
            stats["C"][1] += 1
            if lemma in d1:
                stats["C"][0] += 1
                via_src[d1[lemma][0]] += 1
            else:
                misses.append((seed, side, r["form"], label))
        elif label == "D":
            stats["D"][1] += 1
            d2 = {c for p in d1 for c in children(con, p, side)}
            if lemma in d2:
                stats["D"][0] += 1
            else:
                misses.append((seed, side, r["form"], label))
        else:  # N: 그 형태(또는 HanTa 기본형)가 명사 노드로 바로 아래 단계에 있으면 오탐
            form = r["form"].lower()
            cands = {form, hanta_lemma(form[:1].upper() + form[1:])[0].lower()}
            hit = [c for c in cands if c in d1 and is_noun_node(con, c)]
            if hit:
                fps.append((seed, side, r["form"], hit))

    c_ok, c_n = stats["C"]
    d_ok, d_n = stats["D"]
    n_total = sum(1 for r in labels if r["label"] == "N")
    print(f"C(바로 아래 단계): {c_ok}/{c_n} = {c_ok / c_n:.2f}   (사전 {via_src['wiktionary']}, 코퍼스 {via_src['corpus']})")
    print(f"D(두 단계 안):    {d_ok}/{d_n} = {d_ok / d_n:.2f}")
    print(f"N 오탐:           {len(fps)}/{n_total}  {fps}")
    print(f"놓친 것({len(misses)}): {misses}")

    print("\n인덱스 규모:", dict(con.execute("select key, value from meta where key in ('nodes','edges','vocab_limit','min_zipf')").fetchall()))
    print("출처별 간선:", con.execute("select source, count(*) from edge group by source").fetchall())
    print("출처별 합성어:", con.execute("select source, count(*) from node group by source").fetchall())


if __name__ == "__main__":
    main()
