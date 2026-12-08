"""분해 판정 서비스 (포트 8003). 메인 화면이 Next 의 /api/verify 를 거쳐 부른다.

  GET /health           → {"ok": true, "lexicon": 합성어 사전이 켜져 있는가}
  GET /verdict?word=…   → verdict.judge(word) 의 결과 (판정 · 근거 · 요소별 특징)
                          + "check": 그 낱말을 정답과 견준 것 (gold_check.py): 평가 낱말 목록에 있으면 실제 합성어인가의 정답,
                                     참고로 요소를 독립 사전에서 찾아본 결과. 사전 자료가 없으면 {"available": false}

실행: run.bat (dev-all.mjs 가 함께 띄운다)  또는  verify\\run-verify-service.bat
분석 서비스(nlp, 8000)와 같은 파이썬 환경(nlp/.venv)을 쓴다. 판정만 쓸 때는 새로 깔 것이 없다.
정답과 견주는 데에는 verify/data/ 의 자료(사전 · 평가 낱말 목록)와 verify/requirements.txt 의 패키지가 필요하다(없으면 그 부분만 건너뛴다).
"""

from __future__ import annotations

import re
import threading
import unicodedata
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query

import wikt
from gold_check import check_split, preload
from verdict import judge, lexicon


@asynccontextmanager
async def lifespan(_app: FastAPI):
    preload()  # 정답과 견주는 데 쓰는 사전 · 평가 낱말 목록을 백그라운드에서 미리 불러 둔다 (첫 요청이 기다리지 않게)
    threading.Thread(target=wikt.available, daemon=True).start()  # 사전 조회 표도 미리 (새 컴퓨터에서는 처음 한 번 만든다: 수십 초)
    yield


app = FastAPI(title="Zerlegungsprüfung", docs_url=None, redoc_url=None, lifespan=lifespan)
WORD_RE = re.compile(r"^[A-Za-zÄÖÜäöüß-]{2,40}$")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "lexicon": lexicon.available()}


@app.get("/verdict")
def verdict(word: str = Query(..., min_length=1, max_length=80)) -> dict:
    w = unicodedata.normalize("NFC", word.strip())
    if not WORD_RE.match(w):
        raise HTTPException(status_code=422, detail="독일어 단어 하나만 입력해 주세요. (알파벳·ä ö ü ß, 2~40자)")
    try:
        out = judge(w).to_dict()
    except Exception as err:  # noqa: BLE001 — 화면에는 판정 없이도 진단이 나가야 하므로 여기서 막는다
        raise HTTPException(status_code=500, detail=f"판정 중 오류가 났어요: {type(err).__name__}") from err
    try:
        out["check"] = check_split(out["word"], out["elements"])
    except Exception as err:  # noqa: BLE001 — 사전 채점이 실패해도 판정은 나간다
        out["check"] = {"available": False, "reason": type(err).__name__}
    return out
