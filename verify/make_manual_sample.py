"""사람이 o / x / ? 로 라벨링할 표본 리스트를 뽑는다 → verify/results/manual_sample.csv (사람에게 줄 것), manual_sample_key.csv (열쇠: 보지 말 것)

모집단: 독일어판 Wiktionary 의 명사 표제어 가운데 페이지의 합성어 사전에 없는 것(처음 보는 낱말 = 평가의 주 지표 범위), 알파벳만, 5~25글자.
합성어 사전에 없는 Wiktionary 명사는 대부분 합성어가 아니라서(합성어는 거의 다 사전에 들어 있다) 그냥 뽑으면 합성어가 3%뿐이다. 그래서 Wiktionary 의 구분(compound · derivation · simple)별로 정해진 수를 무작위로 뽑는다.
이 구분은 뽑는 층일 뿐 정답이 아니다(정답은 사람이 적는다). 그래서 표본의 합성어 비율은 설계한 값이고 실제 입력의 비율이 아니다 — 비율에 따라 달라지는 정밀도는 층별로 따로 본다. 만들어 낸 없는 말은 넣지 않는다.
400개 = 연습용 100(앞 100줄) + 시험용 300(뒤 300줄). 앞 100줄은 규칙을 다듬을 때 쓰고, 뒤 300줄은 규칙을 확정한 뒤 한 번만 쓴다 — 사람은 어느 줄이 어느 쪽인지 몰라도 된다.
사람에게 주는 파일에는 정답(Wiktionary 의 구분)도, 페이지의 판정도, 빈도도 넣지 않는다 (보고 따라 적지 않게). 열쇠 파일에만 있다.

이 스크립트는 판정(verdict.py)도 정답(gold.py)도 아니고 표본 추출 도구다: 모집단은 Wiktionary 에서, 열쇠의 판정은 시스템에서 읽는다.
실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/make_manual_sample.py
"""

from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "nlp")):
    if p not in sys.path:
        sys.path.insert(0, p)

import pyarrow.parquet as pq  # noqa: E402
import lexicon  # noqa: E402
from verdict import judge  # noqa: E402

SEED = 20261207
BANDS = (("흔함", 3.8, 99.0), ("보통", 3.0, 3.8), ("드묾", 1.5, 3.0))  # (이름, zipf 하한, 상한). 열쇠에 적을 뿐 뽑는 기준이 아니다
STRATA = ("compound", "derivation", "simple")  # Wiktionary 의 구분
PER_STRATUM = {"dev": (35, 33, 32), "test": (105, 97, 98)}
OUT = HERE / "results"


def main() -> None:
    table = pq.read_table(ROOT / "nlp/data/de.parquet", columns=["word", "pos", "zipf", "morph_type"]).to_pylist()
    pos_of = lambda r: "|".join(r["pos"]) if isinstance(r["pos"], list) else str(r["pos"])  # noqa: E731
    print("pos 분포(상위):", Counter(pos_of(r) for r in table).most_common(6))
    in_eval: dict[str, str] = {}
    for line in (HERE / "data/eval_items.jsonl").open(encoding="utf-8"):
        it = json.loads(line)
        in_eval[it["word"]] = it["part"]
    pool: list[dict] = []
    for r in table:
        w = r["word"] or ""
        if not (5 <= len(w) <= 25 and w.isalpha() and w[0].isupper()) or r["zipf"] is None:
            continue
        if not any(t in pos_of(r).lower() for t in ("noun", "substantiv")) or "name" in pos_of(r).lower() or "eigenname" in pos_of(r).lower():
            continue  # 명사만, 이름(고유명사) 표제어는 뺀다
        if lexicon.lookup_compound(w) is not None:  # 페이지의 합성어 사전에 있는 낱말은 답을 아는 셈이라 뺀다
            continue
        pool.append(r)
    pool = [r for r in pool if r["morph_type"] in STRATA and r["zipf"] >= BANDS[-1][1]]
    print("모집단", len(pool))
    rng = random.Random(SEED)
    band_of = lambda z: next(name for name, lo, hi in BANDS if lo <= z < hi)  # noqa: E731
    picked: dict[str, list[dict]] = {"dev": [], "test": []}
    for k, stratum in enumerate(STRATA):
        group = [r for r in pool if r["morph_type"] == stratum]
        print(f"  {stratum}: 모집단 {len(group)}개")
        rng.shuffle(group)
        need = {part: PER_STRATUM[part][k] for part in picked}
        assert len(group) >= sum(need.values()), f"{stratum} 층이 모자란다"
        i = 0
        for part in ("dev", "test"):
            for r in group[i : i + need[part]]:
                picked[part].append({**r, "band": band_of(r["zipf"])})
            i += need[part]
    for part in picked:
        rng.shuffle(picked[part])  # 구간 순서가 보이지 않게
    rows = [{**r, "part": part} for part in ("dev", "test") for r in picked[part]]
    assert len({r["word"] for r in rows}) == len(rows)

    OUT.mkdir(exist_ok=True)
    with (OUT / "manual_sample.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["번호", "낱말", "판단 (o = 합성어 · x = 합성어 아님 · ? = 모르겠음)", "메모"])
        for n, r in enumerate(rows, 1):
            w.writerow([n, r["word"], "", ""])
    with (OUT / "manual_sample_key.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["번호", "낱말", "부분", "빈도 구간", "zipf", "평가 목록", "Wiktionary 구분", "페이지 판정", "까닭", "페이지의 분해"])
        for n, r in enumerate(rows, 1):
            v = judge(r["word"])
            w.writerow([n, r["word"], r["part"], r["band"], round(r["zipf"], 2), in_eval.get(r["word"], "없음"), r["morph_type"], v.verdict, v.reason, " + ".join(e.text for e in v.elements)])
    print("쓴 줄", len(rows), "→", OUT / "manual_sample.csv", "/ manual_sample_key.csv")
    print("평가 목록과 겹침:", Counter(in_eval.get(r["word"], "없음") for r in rows))
    print("Wiktionary 구분:", Counter(r["morph_type"] for r in rows), "· 빈도 구간:", Counter(r["band"] for r in rows))


if __name__ == "__main__":
    main()
