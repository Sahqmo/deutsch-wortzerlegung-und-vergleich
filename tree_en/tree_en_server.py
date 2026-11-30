"""영어 단어 가지치기 트리 조회 서비스. `python -m uvicorn tree_en_server:app --port 8002` (tree_en 폴더에서). run-tree-en-service.bat 참고.

  GET /tree?word=transportation      입력을 형태소로 나누고 형태소마다 좌우 첫 가지
  GET /branches?key=port&side=head   카드 하나의 한 쪽 아래 단계
  GET /health
독일어 서비스(tree/tree_server.py)와 같은 주소·응답 모양. noun · also 는 받기만 하고 쓰지 않는다(영어에는 해당 없음).
"""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Query

import tree_en_lookup as lookup

Limit = Query(30, ge=1, le=100, description="한 쪽에 돌려줄 가지 수 (빈도 높은 순)")
MinZipf = Query(0.0, ge=0, le=8, description="이보다 드문 말은 뺀다. 0 이면 모두")

app = FastAPI(title="English word tree lookup")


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
def tree(word: str = Query(..., max_length=100), limit: int = Limit, noun: bool = Query(True), min_zipf: float = MinZipf) -> dict:
    return _guard(lambda: lookup.tree(word, limit=limit, min_zipf=min_zipf))


@app.get("/branches")
def branches(
    key: str = Query(..., max_length=100),
    side: Literal["head", "tail"] = Query(..., description="head = 이 말이 앞에 오는 말(오른쪽 가지), tail = 뒤에 오는 말(왼쪽 가지)"),
    limit: int = Limit,
    offset: int = Query(0, ge=0),
    noun: bool = Query(True),
    min_zipf: float = MinZipf,
    also: str = Query("", max_length=200),
) -> dict:
    return _guard(lambda: lookup.branches_of(key, side, limit=limit, offset=offset, min_zipf=min_zipf))
