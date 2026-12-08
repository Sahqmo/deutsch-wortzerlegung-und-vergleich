"""시스템 쪽 예측 덤프: 평가 항목마다 페이지의 분해·판정(verdict.judge)과 비교 도구의 결과를 적는다 → verify/data/pred_<조건>.jsonl

정답용 독립 사전은 여기서 읽지 않는다(gold.py 를 가져오지 않는다).

조건:
  on   지금 페이지 그대로 (Wiktionary 합성어 사전 조회 + 규칙)
  off  합성어 사전 조회를 끈 것 (규칙만). nlp/lexicon.py 가 LEXICON_PATH 를 읽으므로, 없는 경로를 주면 기존 파일을 고치지 않고 꺼진다.

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/predict.py on|off [resume]
  resume  중간에 끊긴 덤프를 잇는다(온전한 줄은 살리고 그 뒤부터). 판정 코드를 고친 뒤에는 쓰지 않는다.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def main(cond: str, resume: bool = False) -> None:
    if cond == "off":
        os.environ["LEXICON_PATH"] = str(DATA / "__no_lexicon__.sqlite")  # 없는 파일 → 사전 비활성
    else:
        os.environ.pop("LEXICON_PATH", None)
    for p in (str(HERE), str(HERE.parent / "nlp")):
        if p not in sys.path:
            sys.path.insert(0, p)

    import lexicon  # noqa: PLC0415
    from compound_split import char_split  # noqa: PLC0415
    from german import _tagger  # noqa: PLC0415
    from rule import DEFAULT  # noqa: PLC0415
    from verdict import judge  # noqa: PLC0415

    assert lexicon.available() == (cond == "on"), "사전 조건이 뜻대로 걸리지 않았다"

    def charsplit(word: str) -> dict:
        try:
            score, a, b = char_split.split_compound(word)[0]
        except Exception:  # noqa: BLE001
            return {"score": None, "cut": None}
        return {"score": round(float(score), 3), "cut": len(a) if (a + b).lower() == word.lower() else None}

    def hanta(word: str) -> dict:
        """HanTa 단독: 형태소 분석에서 연결요소·접미사가 아닌 조각이 둘 이상이면 합성어로 본다."""
        try:
            parts = _tagger.analyze(word, taglevel=3)[1]
        except Exception:  # noqa: BLE001
            return {"n": 0, "parts": []}
        content = [l for l, p in parts if not p.startswith(("FUGE", "SUF", "PREF"))]
        return {"n": len(content), "parts": [[l, p] for l, p in parts]}

    items = [json.loads(line) for line in (DATA / "eval_items.jsonl").open(encoding="utf-8")]
    out_path = DATA / f"pred_{cond}.jsonl"
    done: list[str] = []
    if resume and out_path.exists():
        # 중간에 끊긴 덤프를 잇는다: 온전한 줄까지만 살리고 그 뒤부터 만든다.
        # 살리는 줄은 평가 항목의 순서와 같고 규칙 값(params)이 지금과 같아야 한다. 판정 코드(verdict.py · scan.py · typo.py)를 고친 뒤에는 쓰지 말 것 — 앞부분이 옛 판정이다.
        now = json.loads(json.dumps(dict(DEFAULT)))
        for line in out_path.open(encoding="utf-8"):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:  # 쓰다 끊긴 마지막 줄
                break
            if len(done) >= len(items) or rec["id"] != items[len(done)]["id"] or rec["verdict"]["params"] != now:
                break
            done.append(line if line.endswith("\n") else line + "\n")
        tmp = out_path.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8") as f:  # 끊긴 꼬리를 잘라 낸 파일로 바꿔 놓고(한 번에), 그 뒤에 덧붙인다
            f.writelines(done)
        os.replace(tmp, out_path)
        print(f"  [{cond}] 이어서: 이미 있는 {len(done)}개를 살리고 {len(items) - len(done)}개를 더 만든다", flush=True)
    t0 = time.time()
    with out_path.open("a" if done else "w", encoding="utf-8") as f:
        for n, it in enumerate(items[len(done):], len(done) + 1):
            v = judge(it["word"]).to_dict()
            rec = {"id": it["id"], "verdict": v}
            if cond == "on":  # 비교 도구는 사전 조건과 무관하므로 한 번만
                rec["charsplit"] = charsplit(it["word"])
                rec["hanta"] = hanta(it["word"])
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if n % 5000 == 0:
                print(f"  [{cond}] {n}/{len(items)}  {time.time() - t0:.0f}s", flush=True)
    print(f"{out_path.name}: {len(items)}개, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "on", resume="resume" in sys.argv[2:])
