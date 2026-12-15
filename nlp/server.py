"""분석 서비스. `python -m uvicorn server:app --port 8000` (nlp 폴더에서) 로 실행."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from pipeline import analyze, normalize_input
from translator import GtxTranslator
from wikt_translator import WiktFirstTranslator

log = logging.getLogger("nlp")
app = FastAPI(title="German compound analyzer")
# 낱말 전체의 영어·한국어 번역은 Wiktionary 번역표를 먼저 보고, 없을 때만 번역기를 쓴다(wikt_translator.py)
translator = WiktFirstTranslator(GtxTranslator())


class Req(BaseModel):
    word: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/translate")
def translate_endpoint(word: str) -> dict:
    """번역만 돌려준다(분해·정렬·점수 없음). 합성어로 판정되지 않은 낱말에도 영어·한국어 번역은 보여 주려고 만든 것.
    영어·한국어를 따로 본다: Wiktionary 번역표에 있으면 그것, 없으면 번역기. 한 언어가 실패해도 다른 언어는 돌려준다."""
    w = normalize_input(word)
    if not w or len(w) > 40:
        raise HTTPException(status_code=422, detail="독일어 단어 하나만 입력해 주세요.")
    out: dict = {"word": w}
    failed = 0
    for lang in ("en", "ko"):
        try:
            cands, source = translator.lookup_main_src(w, lang)
        except RuntimeError as e:  # 번역기 호출 실패
            log.warning("translator error: %s", e)
            failed += 1
            out[lang] = {"text": None, "alternatives": [], "source": None}
            continue
        cands = [c for c in cands if c]
        text = cands[0] if cands else None
        if lang == "en" and text and text[:1].isupper() and text[1:] == text[1:].lower():
            text = text[:1].lower() + text[1:]  # 분석 화면과 같은 규칙: 문장 첫 글자 대문자 한 개는 소문자로
        seen = {(text or "").lower()}
        alts = [c for c in cands[1:] if not (c.lower() in seen or seen.add(c.lower()))][:3]
        out[lang] = {"text": text, "alternatives": alts, "source": source if text else None}
    if failed == 2:
        raise HTTPException(status_code=502, detail="번역 서비스에 연결하지 못했어요.")
    return out


@app.post("/analyze")
def analyze_endpoint(req: Req) -> dict:
    try:
        return analyze(req.word, translator)
    except RuntimeError as e:  # 번역기 호출 실패
        log.warning("translator error: %s", e)
        raise HTTPException(status_code=502, detail="번역 서비스에 연결하지 못했어요.") from e
