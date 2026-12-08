"""입력한 낱말 하나를 정답과 견준다 — 화면의 '정답과 견줘 보면'.

평가(run_eval.py)가 하는 채점을 낱말 하나에 하는 것이다.

  1) 낱말이 정말 합성어인가 (행렬 B, 주 지표): 평가 낱말 목록(data/eval_items.jsonl)에 있는 낱말이면 그 부류가 정답이다.
       compound     영어판 Wiktionary 가 구성요소를 적은 실제 합성어 (기준 분해 seg 가 있다)
       noncompound  합성어가 아닌 실제 낱말
       pseudo       평가용으로 철자를 바꿔 만든 없는 말
     사람이 직접 라벨링한 낱말(results/manual_sample_review.csv 등)이면 그 라벨이 먼저다(human). 화면의 주 결과인 합친 confusion matrix 와 같은 규칙이다.
     어느 쪽에도 없는 낱말은 정답을 모른다(item = None, human = None). 판정이 '합성어 맞음'인가와 견주면 TP / FP / FN / TN 중 한 칸이 된다.
     실제 합성어이고 분해가 있으면, 페이지의 경계가 기준 분해와 같은지도 본다(boundary).
  2) 요소가 실제 단어인가 (행렬 A, 참고): 판정이 낸 요소의 표면형 · 핵어 여부 · 연결요소를 gold.py 의 사전 넷(H·W·D·E)에 물어
     요소마다 real / nonword / notnoun / uncertain 라벨을 얻는다. 모두 real 이면 pos, nonword·notnoun 이 있으면 neg, 그 밖은 unc.

독립성: 판정(verdict.py)은 이 파일을 읽지 않는다. 이 파일은 판정의 근거(HanTa · wordfreq · nlp/lexicon.sqlite)를 읽지 않고,
판정이 낸 요소의 글자(text · final · link)만 받는다.

사전 자료(verify/data/, git 에 올리지 않음)나 spylls 가 없으면 available=False 로 답한다. 판정은 이 채점 없이도 나간다.
사전을 불러오는 데 약 3초, 메모리 약 370MB 가 든다. 서비스가 시작할 때 백그라운드에서 미리 불러 둔다(preload).
"""

from __future__ import annotations

import csv
import json
import threading

from gold import DATA, SOURCES, Gold, split_label

ITEMS = DATA / "eval_items.jsonl"
RESULTS = DATA.parent / "results"
_lock = threading.Lock()
_state: dict = {"tried": False, "gold": None, "items": None, "human": {}}


def _read_items() -> dict[str, dict] | None:
    """평가 낱말 목록: 소문자 낱말 → 부류 · 묶음 · 기준 분해 · 페이지의 합성어 사전에 있었는가. 파일이 없으면 None."""
    try:
        out = {}
        with ITEMS.open(encoding="utf-8") as f:
            for line in f:
                it = json.loads(line)
                out[it["word"].lower()] = {"cls": it["cls"], "part": it["part"], "seg": it["seg"], "seen": bool(it.get("seen"))}
        return out
    except Exception:  # noqa: BLE001
        return None


def _rows(name: str) -> list[list[str]]:
    with (RESULTS / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))[1:]


def _read_human() -> dict[str, dict]:
    """사람이 직접 라벨링한 낱말: 소문자 낱말 → {"label": "o" | "x", "from": "test" | "dev" | "sheet"}.
    첫 표본(manual_sample_review.csv, 채점 뒤 수정은 manual_sample_corrections.csv 로 겹쳐 쓴다)과 두 번째 시트(calibration_sample_review.csv).
    '?'와 빈칸은 싣지 않는다. 파일이 없으면 있는 것만 읽는다. score_manual.py 가 합친 confusion matrix 를 셀 때와 같은 라벨이다."""
    out: dict[str, dict] = {}
    try:
        lab = {r[0]: r[2].strip().lower() for r in _rows("manual_sample_review.csv") if len(r) > 2}
        try:
            for r in _rows("manual_sample_corrections.csv"):
                lab[r[0]] = r[3].strip().lower()
        except Exception:  # noqa: BLE001 — 수정 파일이 없으면 원본 라벨 그대로
            pass
        for k in _rows("manual_sample_key.csv"):
            if lab.get(k[0]) in ("o", "x"):
                out[k[1].lower()] = {"label": lab[k[0]], "from": k[2]}
    except Exception:  # noqa: BLE001
        pass
    try:
        for r in _rows("calibration_sample_review.csv"):
            if len(r) > 2 and r[2].strip().lower() in ("o", "x"):
                out[r[1].lower()] = {"label": r[2].strip().lower(), "from": "sheet"}
    except Exception:  # noqa: BLE001 — 두 번째 시트는 아직 없을 수 있다
        pass
    return out


def _load() -> dict:
    """사전과 평가 낱말 목록을 한 번만 불러온다. 실패해도 다시 시도하지 않는다(서비스를 다시 켜면 다시 시도한다)."""
    with _lock:
        if not _state["tried"]:
            _state["tried"] = True
            try:
                _state["gold"] = Gold()
            except Exception:  # noqa: BLE001 — 자료나 패키지가 없는 환경: 채점만 건너뛴다
                _state["gold"] = None
            _state["items"] = _read_items()
            _state["human"] = _read_human()
        return _state


def preload() -> None:
    threading.Thread(target=_load, daemon=True).start()


def _letters(flags: dict[str, bool]) -> str:
    return "".join(s for s in SOURCES if flags[s])


def _boundary(word: str, elements: list[dict], seg: list[str]) -> str | None:
    """페이지의 경계 vs 기준 분해의 경계: same | finer(더 잘게 나눔) | coarser(덜 나눔) | cross(어긋남). run_eval.py 8절과 같은 셈법."""
    mine, pos = set(), 0
    for e in elements[:-1]:
        pos += len(e["text"]) + len(e["link"])
        mine.add(pos)
    if pos + len(elements[-1]["text"]) != len(word):
        return None
    ref, pos = set(), 0
    for s in seg[:-1]:
        pos += len(s)
        ref.add(pos)
    return "same" if mine == ref else "finer" if ref < mine else "coarser" if mine < ref else "cross"


def check_split(word: str, elements: list[dict]) -> dict:
    """elements: 판정이 낸 요소(text, final, link). 분해가 없으면 빈 목록."""
    state = _load()
    gold, items = state["gold"], state["items"]
    if gold is None:
        return {"available": False, "reason": "dictionaries"}
    out = []
    for e in elements:
        g = gold.element(e["text"], e["final"], e["link"])
        out.append({"text": e["text"], "final": e["final"], "link": e["link"], "label": g["label"], "via": _letters(g["via"]), "noun": _letters(g["noun"])})
    item = items.get(word.lower()) if items is not None else None
    human = state["human"].get(word.lower())
    # 화면의 주 결과(합친 confusion matrix)의 숫자에 들어 있는 낱말인가: 자동 평가의 시험용 · 처음 보는 낱말이거나, 사람이 라벨링한 시험용 낱말
    counted = bool((item and item["part"] == "test" and not item["seen"]) or (human and human["from"] in ("test", "sheet")))
    return {
        "available": True,
        "items": items is not None,  # 평가 낱말 목록을 읽을 수 있었는가
        "item": item,  # 이 낱말의 자동 정답(부류 · 묶음 · 기준 분해). 목록에 없으면 None
        "human": human,  # 사람이 직접 라벨링한 정답. 있으면 자동 정답보다 먼저 쓴다. 없으면 None
        "counted": counted,
        "boundary": _boundary(word, elements, item["seg"]) if item and item["cls"] == "compound" and elements else None,
        "split": split_label([e["label"] for e in out]) if out else None,
        "elements": out,
        "word_via": _letters(gold.votes(word.lower())),  # 낱말 통째로 받는 사전
    }
