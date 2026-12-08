"""사람이 o / x / ? 로 라벨링할 두 번째 표본: 큰 자동 평가(시험용 · 처음 보는 낱말)의 정답을 사람 라벨로 보정하기 위한 낱말 → results/calibration_sample.csv (사람에게 줄 것), calibration_sample_key.csv (열쇠: 보지 말 것)

자동 평가의 낱말을 (자동 정답 × 페이지 판정) 네 칸으로 나누고, 칸마다 사람 라벨이 일정 수가 되도록 모자란 만큼만 새로 뽑는다 (verify/calibrate.py 가 이 라벨로 보정한다).
이미 사람이 라벨링한 낱말(manual_sample_review.csv)은 다시 뽑지 않고 그 라벨을 쓴다.
  FP 칸(자동 정답은 합성어가 아닌데 페이지는 ‘맞음’): 전수 (79개). 정답 오류가 몰려 있는 칸이라서다.
  FN 칸: 100개 · TP 칸: 60개 · TN 칸: 60개까지 무작위.
만들어 낸 없는 말(pseudo)은 뽑지 않는다 — 사람도 합성어가 아니라고 본다고 가정한다.
사람에게 주는 파일에는 자동 정답도 페이지 판정도 칸 이름도 없고, 줄 순서도 섞었다 (보고 따라 적지 않게). 열쇠 파일에만 있다.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/make_calibration_sample.py
"""

from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "nlp")):
    if p not in sys.path:
        sys.path.insert(0, p)

from calibrate import CELLS, big_cells  # noqa: E402

SEED = 20261208
TARGET = {"FP": None, "FN": 100, "TP": 60, "TN": 60}  # None = 전수
OUT = HERE / "results"


def load(path: Path) -> list[list[str]]:
    return list(csv.reader(path.open(encoding="utf-8-sig", newline="")))[1:]


def already_labeled() -> dict[str, bool]:
    lab = {r[0]: r[2].strip().lower() for r in load(OUT / "manual_sample_review.csv")}
    for r in load(OUT / "manual_sample_corrections.csv"):
        lab[r[0]] = r[3].strip().lower()
    return {k[1]: lab[k[0]] == "o" for k in load(OUT / "manual_sample_key.csv") if lab[k[0]] in ("o", "x")}


def main() -> None:
    human = already_labeled()
    cells, pseudo = big_cells()
    rng = random.Random(SEED)
    rows: list[tuple[str, str]] = []  # (낱말, 칸)
    print("칸    큰 평가   이미 라벨   목표   새로 뽑음")
    for c in CELLS:
        words = cells[c]
        have = [w for w in words if w in human]
        todo = [w for w in words if w not in human]
        rng.shuffle(todo)
        want = len(words) if TARGET[c] is None else TARGET[c]
        new = todo[: max(0, want - len(have))]
        rows += [(w, c) for w in new]
        print(f"{c}  {len(words):7d}  {len(have):8d}  {want:6d}  {len(new):8d}")
    rng.shuffle(rows)
    OUT.mkdir(exist_ok=True)
    with (OUT / "calibration_sample.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["번호", "낱말", "판단 (o = 합성어 · x = 합성어 아님 · ? = 모르겠음)", "메모"])
        for n, (word, _) in enumerate(rows, 1):
            w.writerow([n, word, "", ""])
    with (OUT / "calibration_sample_key.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["번호", "낱말", "칸 (자동 정답 × 페이지 판정)"])
        for n, (word, cell) in enumerate(rows, 1):
            w.writerow([n, word, cell])
    print("쓴 줄", len(rows), "· 칸별:", dict(Counter(c for _, c in rows)), "→", OUT / "calibration_sample.csv")
    print(f"없는 말은 뽑지 않음 (맞음 {pseudo['pos']} · 그 밖 {pseudo['neg']}, 사람도 합성어가 아니라고 가정)")


if __name__ == "__main__":
    main()
