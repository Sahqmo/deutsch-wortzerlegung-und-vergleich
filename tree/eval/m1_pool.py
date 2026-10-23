"""M1: 분석기 비교용 후보 목록을 만든다.

시드 단어마다 독일어 코퍼스(wordfreq) 어휘에서 '시드로 시작하는 말'(head) 또는 '시드로 끝나는 말'(tail, 굴절 어미 포함)을 뽑아
빈도 높은 순으로 잘라 CSV 로 저장한다. 이 목록의 정답(label, lemma)은 m1_labels.csv 에 사람이 적는다.

실행: nlp/.venv/Scripts/python tree/eval/m1_pool.py
"""

import csv
from pathlib import Path

from wordfreq import top_n_list, zipf_frequency

OUT = Path(__file__).with_name("m1_pool.csv")
SEEDS = [("Regen", "head"), ("Sonne", "head"), ("Schirm", "tail")]
PER_SEED = 45
TAIL_ENDINGS = ["", "e", "en", "s", "es", "n"]  # 굴절 어미 (Regenschirm, Regenschirme, Regenschirmen …)


def candidates(seed: str, side: str, vocab: list[str]) -> list[str]:
    low = seed.lower()
    if side == "head":
        found = [w for w in vocab if w.startswith(low) and len(w) >= len(low) + 3]
    else:
        ends = tuple(low + e for e in TAIL_ENDINGS)
        found = [w for w in vocab if w.endswith(ends) and len(w) >= len(low) + 3]
    return sorted(found, key=lambda w: -zipf_frequency(w, "de"))[:PER_SEED]


def main() -> None:
    vocab = top_n_list("de", 600000)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "side", "form", "zipf"])
        for seed, side in SEEDS:
            for form in candidates(seed, side, vocab):
                w.writerow([seed, side, form, f"{zipf_frequency(form, 'de'):.2f}"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
