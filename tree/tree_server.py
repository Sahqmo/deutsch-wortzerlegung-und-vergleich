"""단어 가지치기 트리 조회 서비스. `python -m uvicorn tree_server:app --port 8001` (tree 폴더에서) 로 실행. run-tree-service.bat 참고.

  GET /tree?word=Regenschirm        입력을 요소로 나누고 요소마다 좌우 첫 가지
  GET /branches?key=regen&side=head  카드 하나의 한 쪽 아래 단계(더 보기·펼치기)
  GET /rank?word=Kugelschreiber      합성어가 요소마다의 가지 목록에서 몇 번째로 흔한가(메인 화면 블록 클릭)
  GET /health
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query

import tree_lookup as lookup

Limit = Query(30, ge=1, le=100, description="한 쪽에 돌려줄 가지 수 (빈도 높은 순)")
MinZipf = Query(0.0, ge=0, le=8, description="이보다 드문 합성어는 뺀다. 0 이면 모두")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:  # 분석기·사전을 미리 불러 첫 요청이 느리지 않게 한다
        lookup.tree("Regenschirm", limit=1)
    except lookup.IndexMissing:
        pass  # /health 가 알려 준다
    yield


app = FastAPI(title="Word tree lookup", lifespan=lifespan)


def _guard(call):
    try:
        return call()
    except lookup.InputError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except lookup.IndexMissing as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


@app.get("/health")
def health() -> dict:
    return lookup.health()


@app.get("/tree")
def tree(
    word: str = Query(..., max_length=100),
    limit: int = Limit,
    noun: bool = Query(True, description="명사 합성어만"),
    min_zipf: float = MinZipf,
) -> dict:
    return _guard(lambda: lookup.tree(word, limit=limit, noun_only=noun, min_zipf=min_zipf))


@app.get("/rank")
def rank(
    word: str = Query(..., max_length=100, description="진단한 합성어 (Kugelschreiber)"),
    noun: bool = Query(True, description="명사 합성어만 세기"),
) -> dict:
    """합성어가 요소마다의 가지 목록에서 몇 번째로 흔한가: Kugel 뒤 목록에서 Kugelschreiber 의 순위, Schreiber 앞 목록에서의 순위."""
    return _guard(lambda: lookup.rank(word, noun_only=noun))


@app.get("/branches")
def branches(
    key: str = Query(..., max_length=100, description="/tree 가 준 카드의 key"),
    side: Literal["head", "tail"] = Query(..., description="head = 이 단어가 앞에 오는 합성어(오른쪽 가지), tail = 뒤에 오는 합성어(왼쪽 가지)"),
    limit: int = Limit,
    offset: int = Query(0, ge=0),
    noun: bool = Query(True, description="명사 합성어만"),
    min_zipf: float = MinZipf,
    also: str = Query("", max_length=200, description="같은 요소의 다른 키들(쉼표로 구분). /tree 응답의 keys[1:] — 첫 쪽과 같은 목록의 다음 쪽을 얻으려고"),
) -> dict:
    extra = tuple(k for k in also.split(",") if k.strip())
    return _guard(lambda: lookup.branches_of(key, side, also=extra, limit=limit, offset=offset, noun_only=noun, min_zipf=min_zipf))
