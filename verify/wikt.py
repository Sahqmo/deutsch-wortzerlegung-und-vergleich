"""사전 조회(6단계)에 쓰는 표: 독일어판 Wiktionary 표제어 → (어원란이 차용어라고 적었는가, 음절 나눔).

왜 필요한가: 지금까지의 판정은 '나눈 조각이 실제 단어인가'만 본다. 그래서 다른 언어에서 통째로 들어온 낱말이 우연히 단어 둘로 갈리면
(Schokolade → Schoko + Lade, Transport → Trans + Port) '합성어 맞음'이 나왔고, 음절 경계가 아닌 자리에서 가른 분해(Zinnober → Zinn + Ober,
Generation → Gen + Ration)도 걸러 낼 근거가 없었다. 사전은 이 둘을 낱말마다 적어 두었다.

읽는 것 (nlp/data/de.parquet — 합성어 사전 nlp/lexicon.sqlite 를 만든 것과 같은 파일):
  etymology_text  어원란. 'entlehnt · Entlehnung · Lehnwort · Fremdwort' 가 있으면 차용어로 본다(loan).
                  다만 번역 차용(Lehnübersetzung · Lehnbildung · lehngebildet …)이나 합성(Kompositum · zusammengesetzt · Zusammensetzung …)을 말하는 어원란은 뺀다:
                  Wolkenkratzer 는 skyscraper 를 옮겨 만든 독일어 합성어이고, Boxkampf 의 어원란은 차용과 합성을 함께 적는다.
  hyphenation     음절 나눔(Worttrennung: Zin·no·ber). 독일어 맞춤법에서 합성어는 구성요소의 경계에서 나뉘므로(Staub·sau·ger, Re·gen·schirm),
                  합성어의 경계는 언제나 음절 경계다. 음절 경계가 아닌 자리에서 가른 분해는 합성어의 경계가 아니다.
  inflection_forms  격 · 수 굴절형(Studenten → Student). 굴절형으로 들어온 낱말도 기본형의 어원란을 보게 한다(음절 나눔은 기본형 것이라 쓰지 않는다).

읽지 않는 것: morph_type(합성어 · 파생어 · 단순어 구분)과 표제어 목록 자체. 평가의 정답은 CompoundPiece(영어판 Wiktionary)와 이 morph_type 으로 만들었으므로
(verify/build_dataset.py), 판정이 그것을 읽으면 답을 보고 푸는 셈이 된다. 어원란의 차용 표지와 음절 나눔은 정답을 만드는 데 쓰지 않은 칸이다.
그래도 같은 사전에서 온 정보이고 표제어인 낱말에서만 작동하므로, 평가에서는 이 조회가 바꾼 것을 따로 떼어 보고한다 (verify/결과.md 18절).

표는 처음 한 번 parquet 에서 뽑아 verify/data/cache/wikt_lookup.json 에 적어 둔다. parquet 도 캐시도 없으면 조회를 하지 않는다(available() = False).
합성어 사전을 끈 조건(predict.py off)에서는 verdict.py 가 이 조회도 하지 않는다 — 둘 다 '사전'이다.

실행(표를 다시 만들 때, 저장소 루트): nlp/.venv/Scripts/python -I -X utf8 verify/wikt.py
"""

from __future__ import annotations

import json
import os
import re
import threading
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PARQUET = ROOT / "nlp" / "data" / "de.parquet"
CACHE = HERE / "data" / "cache" / "wikt_lookup.json"
VERSION = 2  # 표를 만드는 규칙을 바꾸면 올린다 (캐시를 다시 만든다)

# 차용어 표지 (좁게): 어원란이 '빌려 왔다'고 직접 적은 것
RX_LOAN = re.compile(r"entlehn|lehnwort|fremdwort", re.I)
# 차용어 표지 (넓게): '빌려 왔다'는 말 없이 다른 언어에서 왔다고만 적은 것 — von lateinisch operator · aus dem Französischen · lateinisch: cinnābari > mittelhochdeutsch: zinober
_LANG = (r"(?:alt|mittel|neu|spät|vulgär|kirchen|früh)?(?:latein|griech|französ|englisch|italien|spanisch|niederländ|arab|persisch|türk|russisch|hebrä|japan|chines|portugies"
         r"|sanskrit|polnisch|tschech|ungar|jiddisch|dänisch|schwedisch|norweg|afrikaans|malai|hindi|nahuatl|aramä)\w*")
RX_FROM = re.compile(rf"\b(?:von|vom|aus|über)\s+(?:(?:dem|der|den|das|des|die|einem|gleichbedeutend\w*)\s+)*{_LANG}|{_LANG}:?\s[^>\n]{{0,60}}>", re.I)
# 이런 말이 있으면 차용어로 보지 않는다: 번역 차용(독일어 조각으로 옮겨 만든 말)과 합성
RX_NOT = re.compile(r"lehnübersetz|lehnübertrag|lehn\w*bild|lehnpräg|lehnschöpf|nachbild|nachgebildet|kompositum|zusammengesetzt|zusammensetzung|zusammenbildung|zusammenrückung", re.I)
CASE_NUMBER = frozenset({"nominative", "genitive", "dative", "accusative", "singular", "plural"})


def loan_kind(texts: list[str]) -> str:
    """어원란들 → 'strict'(빌려 왔다고 적음) | 'from'(다른 언어에서 왔다고만 적음) | ''. 어원란이 여럿이면(동음이의어) 모두가 차용일 때만 센다."""
    texts = [t for t in texts if t and t.strip()]
    if not texts or any(RX_NOT.search(t) for t in texts):
        return ""
    if all(RX_LOAN.search(t) for t in texts):
        return "strict"
    if all(RX_LOAN.search(t) or RX_FROM.search(t) for t in texts):
        return "from"
    return ""


def build() -> dict:
    """parquet → {"version", "heads": {표제어: [loan_kind, [음절 나눔 …]]}, "forms": {굴절형: 기본형}}."""
    import pyarrow.parquet as pq  # 만들 때만 필요하다

    rows = pq.read_table(PARQUET, columns=["word", "pos", "etymology_text", "hyphenation", "inflection_forms"]).to_pylist()
    ety: dict[str, dict[str, list[str]]] = {}
    syll: dict[str, list[list[str]]] = {}
    infl: dict[str, set[str]] = {}
    for r in rows:
        word = r["word"]
        if not word or not word.isalpha():
            continue
        kind = "noun" if "noun" in (r["pos"] or []) else "other"
        ety.setdefault(word, {"noun": [], "other": []})[kind].append(r["etymology_text"] or "")
        hy = [s for s in (r["hyphenation"] or []) if s]
        if len(hy) >= 1 and "".join(hy).lower() == word.lower() and hy not in syll.setdefault(word, []):
            syll[word].append(hy)
        if kind == "noun":
            for f in r["inflection_forms"] or []:
                form, tags = f.get("form"), set(f.get("tags") or [])
                if form and form.isalpha() and form != word and tags and tags <= CASE_NUMBER:
                    infl.setdefault(form, set()).add(word)
    heads = {}
    for word, by in ety.items():
        texts = by["noun"] if any(t.strip() for t in by["noun"]) else by["noun"] + by["other"]
        heads[word] = [loan_kind(texts), syll.get(word, [])]
    # 굴절형 → 기본형: 그 꼴이 표제어가 아니고 기본형이 하나뿐일 때만 (차용어인 기본형만 적어 둔다 — 굴절형에는 어원란만 쓴다)
    forms = {f: next(iter(ws)) for f, ws in infl.items() if f not in heads and len(ws) == 1 and heads.get(next(iter(ws)), [""])[0]}
    return {"version": VERSION, "heads": heads, "forms": forms}


_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def _table() -> dict | None:
    # 다른 컴퓨터에서 처음 켜면 캐시가 없어 parquet 에서 표를 만든다(수십 초). 서비스가 켜질 때 미리 만드는 쪽과 첫 요청이 겹쳐도
    # 한 번만 만들도록 잠그고, 뒤에 온 쪽은 앞쪽이 적어 둔 캐시를 읽는다. 캐시는 임시 파일에 쓴 뒤 바꿔 끼워 반쯤 쓴 파일이 남지 않게 한다.
    with _LOCK:
        if CACHE.exists():
            try:
                data = json.loads(CACHE.read_text(encoding="utf-8"))
                if data.get("version") == VERSION:
                    return data
            except (OSError, ValueError):
                pass
        if not PARQUET.exists():
            return None
        try:
            data = build()
        except Exception:  # noqa: BLE001 — pyarrow 가 없거나 파일이 깨졌으면 조회 없이 간다
            return None
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, CACHE)
        return data


def available() -> bool:
    return _table() is not None


def lookup(word: str) -> dict | None:
    """낱말 → {"head": 표제어, "loan": 'strict' | 'from' | '', "syll": [음절 나눔 …](굴절형으로 찾았으면 빈 목록)} | None(표제어가 아니거나 표가 없다)."""
    table = _table()
    if not table or not word:
        return None
    for w in dict.fromkeys((word, word[:1].upper() + word[1:])):
        hit = table["heads"].get(w)
        if hit is not None:
            return {"head": w, "loan": hit[0], "syll": hit[1]}
    for w in dict.fromkeys((word, word[:1].upper() + word[1:])):
        head = table["forms"].get(w)
        if head is not None:
            return {"head": head, "loan": table["heads"][head][0], "syll": []}
    return None


if __name__ == "__main__":
    import collections

    if CACHE.exists():
        CACHE.unlink()
    _table.cache_clear()
    t = _table()
    if t is None:
        raise SystemExit(f"{PARQUET} 가 없다")
    kinds = collections.Counter(v[0] or "-" for v in t["heads"].values())
    print(f"표제어 {len(t['heads'])}개 (차용 표지: {dict(kinds)}), 음절 나눔 있는 표제어 {sum(1 for v in t['heads'].values() if v[1])}개, 굴절형 {len(t['forms'])}개 → {CACHE}")
    for w in ("Schokolade", "Zinnober", "Generation", "Transport", "Studenten", "Rucksack", "Staubsauger", "Regenschirm", "Wolkenkratzer", "Seekuh", "Operator", "Haus"):
        print(" ", w, lookup(w))
