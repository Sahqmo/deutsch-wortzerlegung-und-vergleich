"""5단계 덤프에 사전 조회(6단계)를 덧붙여 6단계 덤프를 만든다 → verify/data/pred_<조건>.jsonl  (predict.py 를 통째로 다시 돌리는 대신)

사전 조회는 5단계까지의 판정 뒤에 붙는 단계다: judge(w) = _lookup(_spelling(_judge(w))).  그래서
  · 조회가 판정을 바꾸지 않는 낱말(표제어가 아니거나, 합성어 사전에 통째로 있거나, 차용어가 아니고 음절 경계도 맞는 낱말)은
    5단계 덤프의 줄에 조회 결과(wikt)와 새 규칙 값(params)만 덧붙이면 predict.py 가 새로 만든 줄과 같다.
  · 조회가 판정을 바꿀 수 있는 낱말(차용어이거나, '합성어 맞음'인데 음절 경계가 어긋나는 낱말)만 judge 로 새로 판정한다.
덤프 하나를 통째로 만드는 데 30분쯤 걸려서(낱말 하나에 60ms) 이렇게 한다. 같은지는 predict.py 로 만든 줄과 한 줄씩 대조해서 확인했다(verify/결과.md 18절).

실행(저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/augment_lookup.py on|off <5단계 덤프> [<대조할 predict.py 덤프>]
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def main(cond: str, src: Path, check: Path | None) -> None:
    if cond == "off":
        os.environ["LEXICON_PATH"] = str(DATA / "__no_lexicon__.sqlite")
    else:
        os.environ.pop("LEXICON_PATH", None)
    for p in (str(HERE), str(HERE.parent / "nlp")):
        if p not in sys.path:
            sys.path.insert(0, p)

    import lexicon  # noqa: PLC0415
    import wikt  # noqa: PLC0415
    from rule import DEFAULT, is_loan, syllable_fit  # noqa: PLC0415
    from verdict import judge  # noqa: PLC0415

    assert lexicon.available() == (cond == "on")
    params = json.loads(json.dumps(dict(DEFAULT)))
    items = {}
    for line in (DATA / "eval_items.jsonl").open(encoding="utf-8"):
        it = json.loads(line)
        items[it["id"]] = it
    out_path = DATA / f"pred_{cond}.jsonl.new"
    t0, fresh, n = time.time(), 0, 0
    with src.open(encoding="utf-8") as f, out_path.open("w", encoding="utf-8") as g:
        for line in f:
            rec = json.loads(line)
            v = rec["verdict"]
            assert "wikt" not in v, "이미 6단계 덤프다"
            look = wikt.lookup(v["word"]) if cond == "on" else None
            touched = bool(look) and not v["in_lexicon"] and (
                is_loan({"wikt": look, "in_lexicon": False}) or (v["verdict"] == "ok" and DEFAULT["syllable"] and not syllable_fit(v["elements"], v["word"], look["syll"])))
            if touched:
                rec["verdict"] = judge(items[rec["id"]]["word"]).to_dict()
                fresh += 1
            else:
                v["params"] = params
                v["wikt"], v["resplit"], v["first_split"] = look, False, ""
            g.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    print(f"{out_path.name}: {n}개 (새로 판정 {fresh}개), {time.time() - t0:.0f}s")
    if check and check.exists():
        same = diff = 0
        with out_path.open(encoding="utf-8") as a, check.open(encoding="utf-8") as b:
            for la, lb in zip(a, b):
                try:
                    rb = json.loads(lb)
                except json.JSONDecodeError:  # 쓰는 중인 마지막 줄
                    break
                if json.loads(la) == rb:
                    same += 1
                else:
                    diff += 1
                    if diff <= 5:
                        ra = json.loads(la)
                        keys = [k for k in set(ra["verdict"]) | set(rb["verdict"]) if ra["verdict"].get(k) != rb["verdict"].get(k)]
                        print("  다름:", rb["verdict"]["word"], keys)
        print(f"predict.py 가 만든 줄과 대조: 같음 {same}줄, 다름 {diff}줄")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
