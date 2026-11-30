"""M3: 단어 가지치기 트리 조회 로직. 서비스(tree_server.py)와 분리해 두어 서버 없이 테스트할 수 있다.

두 가지를 한다.
  tree(word)      입력 단어를 요소로 나누고(복합어면 decompose_de + boundary_walk 로 확인), 요소마다 좌우 가지의 첫 쪽을 준다.
  branches(key)   트리의 카드 하나(합성어)를 눌렀을 때 그 아래 한 단계. 깊이는 이 호출을 반복해서 뻗는다.

입력 복합어의 연결요소는 decompose_de 가 주는 평평한 목록을 쓰지 않고, 요소 표면형을 단어 철자에 맞춰 보는 boundary_walk 로 경계마다 구한다.
철자와 맞지 않으면(분석기가 요소를 잘못 잘랐다는 뜻) 쪼개지 않은 채 단어 전체를 한 요소로 보여주고 status 로 알린다.
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from wordfreq import zipf_frequency  # noqa: E402

from build_index import boundary_walk, hanta_lemma  # noqa: E402  (nlp/ 를 sys.path 에 넣어 준다)
from german import decompose_de  # noqa: E402

DB = Path(os.environ.get("TREE_DB", HERE / "tree.sqlite"))
LETTERS = re.compile(r"[A-Za-zÄÖÜäöüß]{2,50}")
SIDES = ("head", "tail")


class InputError(ValueError):
    """입력이 한 단어(글자만)가 아니다."""


class IndexMissing(RuntimeError):
    """tree.sqlite 가 없다."""


# ───────────── 입력 ─────────────


def normalize(raw: str) -> str:
    """앞뒤 공백을 떼고 명사 철자(앞 글자만 대문자)로 맞춘다: krankenhaus·KRANKENHAUS·KrankenHaus → Krankenhaus."""
    word = unicodedata.normalize("NFC", raw).strip()
    if not LETTERS.fullmatch(word):
        raise InputError("독일어 단어 하나를 글자만으로 입력해 주세요. (2~50자, 공백·하이픈·숫자는 안 돼요)")
    low = word.lower()
    return low[:1].upper() + low[1:]


@dataclass
class Split:
    word: str  # 정규화한 입력
    status: str  # single(더 쪼갤 수 없음) | compound(경계를 철자로 확인) | unverified(분석기 결과가 철자와 안 맞아 쪼개지 않음)
    parts: list[str]  # 요소 글자(대소문자는 분석기가 정한 첫 글자, 나머지는 입력 철자)
    links: list[str]  # 경계마다 연결요소 ('' = 없음). 길이 = 요소 수 − 1
    analyzer_parts: list[str] | None = None  # unverified 일 때 분석기가 준 요소(거절한 것)


def split_input(word: str) -> Split:
    """복합어를 합성어 경계에서만 나눈다(접사·접두사 분리·기본형 복원 없음). word 는 normalize 를 거친 것."""
    units, _ = decompose_de(word)
    analyzer = [u.text for u in units]
    if len(analyzer) < 2:
        return Split(word, "single", [word], [])
    walked = boundary_walk(word, analyzer)
    if walked is None:
        return Split(word, "unverified", [word], [], analyzer)
    links, spans = walked
    # 카드 글자는 분석기의 이름(VerTeiler)이 아니라 입력 철자에서 잘라 쓴다. 첫 글자의 대소문자만 분석기를 따른다(명사 = 대문자).
    parts = [part[:1] + word[a + 1 : b] for part, (a, b) in zip(analyzer, spans)]  # word 는 앞 글자만 대문자라 나머지는 소문자 그대로
    return Split(word, "compound", parts, links)


def element_keys(part: str) -> list[str]:
    """요소를 인덱스에서 찾을 키들(기본형 먼저, 표면형). 대문자로 시작하는 요소(명사)만 기본형을 구한다:
    Schirme → [schirm, schirme], Gäns → [gans, gäns]. 소문자 요소(동사 어간·형용사)는 표면형만 쓴다."""
    surface = part.lower()
    if not part[:1].isupper():
        return [surface]
    return list(dict.fromkeys([hanta_lemma(part)[0].lower(), surface]))


# ───────────── 인덱스 ─────────────


@contextmanager
def connect():
    if not DB.exists():
        raise IndexMissing("트리 인덱스(tree/tree.sqlite)가 없어요. 'python tree/build_index.py' 로 먼저 만들어 주세요.")
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    try:
        yield con
    finally:
        con.close()


def present_keys(con: sqlite3.Connection, keys: list[str]) -> list[str]:
    """element_keys 중 인덱스에 실제로 있는 것(합성어 노드이거나 가지의 뿌리). 하나도 없으면 표면형(맨 뒤)만 남긴다.
    HanTa 가 모르는 말에 붙인 엉터리 기본형(liebesbriefschreibe)이 대표 키가 되는 것을 막는다."""
    found = [
        k
        for k in keys
        if con.execute("select 1 from node where key = ?", (k,)).fetchone() or con.execute("select 1 from edge where parent = ? limit 1", (k,)).fetchone()
    ]
    return found or keys[-1:]


def _filters(noun_only: bool, min_zipf: float) -> tuple[str, list]:
    sql, args = "", []
    if noun_only:
        sql += " and n.noun = 1"
    if min_zipf > 0:
        sql += " and n.zipf >= ?"
        args.append(min_zipf)
    return sql, args


def child_counts(con: sqlite3.Connection, children: list[str], noun_only: bool, min_zipf: float) -> dict[str, dict[str, int]]:
    """카드마다 한 단계 아래에 가지가 몇 개 더 있는가 → {키: {head, tail}} (카드를 펼칠 수 있는지 보여주려고)"""
    if not children:
        return {}
    extra, args = _filters(noun_only, min_zipf)
    marks = ",".join("?" * len(children))
    rows = con.execute(
        f"select e.parent, e.side, count(*) from edge e join node n on n.key = e.child where e.parent in ({marks}){extra} group by e.parent, e.side",
        [*children, *args],
    ).fetchall()
    out = {c: {"head": 0, "tail": 0} for c in children}
    for parent, side, n in rows:
        out[parent][side] = n
    return out


def _ranked(con: sqlite3.Connection, keys: list[str], side: str, noun_only: bool, min_zipf: float) -> list[tuple]:
    """keys(같은 말의 기본형·표면형)가 합성어의 앞(head)/뒤(tail)에 오는 합성어 전부, 빈도 높은 순.
    같은 합성어가 여러 키로 잡히면 기본형으로 잡힌 쪽을 둔다. 행 = (child, part, link, via, source, display, zipf)"""
    extra, args = _filters(noun_only, min_zipf)
    marks = ",".join("?" * len(keys))
    rows = con.execute(
        f"select e.child, e.part, e.link, e.via, e.source, n.display, n.zipf from edge e join node n on n.key = e.child "
        f"where e.parent in ({marks}) and e.side = ?{extra}",
        [*keys, side, *args],
    ).fetchall()
    best: dict[str, tuple] = {}
    for row in rows:
        if row[0] not in best or (row[3] == "lemma" and best[row[0]][3] != "lemma"):
            best[row[0]] = row
    return sorted(best.values(), key=lambda r: (-r[6], r[4] != "wiktionary", r[0]))  # 빈도 ↓, 사전 출처 먼저, 가나다


def branches(
    con: sqlite3.Connection, keys: list[str], side: str, *, limit: int = 30, offset: int = 0, noun_only: bool = True, min_zipf: float = 0.0
) -> dict:
    """keys 의 한 쪽 가지 목록의 한 쪽(page). 빈도 높은 순."""
    ranked = _ranked(con, keys, side, noun_only, min_zipf)
    page = ranked[offset : offset + limit]
    more = child_counts(con, [r[0] for r in page], noun_only, min_zipf)
    items = [
        {"key": k, "display": display, "part": part, "link": link, "via": via, "source": source, "zipf": zipf, "more": more[k]}
        for k, part, link, via, source, display, zipf in page
    ]
    return {"total": len(ranked), "offset": offset, "items": items}


def zipf_of(con: sqlite3.Connection, keys: list[str]) -> float:
    """요소의 빈도. 인덱스에 합성어로 있으면 굴절형을 합산한 값, 없으면(단일어) wordfreq 의 그 형태 하나의 값."""
    for k in keys:
        row = con.execute("select zipf from node where key = ?", (k,)).fetchone()
        if row:
            return row[0]
    return round(zipf_frequency(keys[0], "de"), 2)


# ───────────── 서비스 입구 ─────────────


def tree(raw: str, *, limit: int = 30, noun_only: bool = True, min_zipf: float = 0.0) -> dict:
    sp = split_input(normalize(raw))
    with connect() as con:
        elements = []
        for text in sp.parts:
            keys = present_keys(con, element_keys(text))
            head = branches(con, keys, "head", limit=limit, noun_only=noun_only, min_zipf=min_zipf)
            tail = branches(con, keys, "tail", limit=limit, noun_only=noun_only, min_zipf=min_zipf)
            zipf = zipf_of(con, keys)
            elements.append(
                {"text": text, "key": keys[0], "keys": keys, "zipf": zipf, "known": zipf > 0 or head["total"] + tail["total"] > 0, "head": head, "tail": tail}
            )
    out = {"input": raw.strip(), "word": sp.word, "wordKey": sp.word.lower(), "status": sp.status, "links": sp.links, "elements": elements}
    if sp.analyzer_parts:
        out["analyzerParts"] = sp.analyzer_parts
    return out


MAX_ALSO = 3


def branches_of(
    key: str, side: str, *, also: tuple[str, ...] = (), limit: int = 30, offset: int = 0, noun_only: bool = True, min_zipf: float = 0.0
) -> dict:
    """카드 하나(인덱스 키)의 한 쪽 가지. 키는 /tree 가 준 key(소문자 기본형).
    also: 같은 요소의 다른 키들(/tree 응답의 keys[1:]). 요소가 기본형·표면형 키를 여럿 가지면(kranke, krank) /tree 의 첫 쪽이 그 키들을 합쳐서 만든 것이라,
    '더 보기' 가 같은 목록의 다음 쪽이 되려면 같은 키들로 조회해야 한다."""
    if side not in SIDES:
        raise InputError("side 는 head 또는 tail 이어야 해요.")
    keys = list(dict.fromkeys(k.strip().lower() for k in (key, *also)))
    if len(keys) > 1 + MAX_ALSO:
        raise InputError(f"also 는 {MAX_ALSO}개까지만 받아요.")
    if not all(LETTERS.fullmatch(k) for k in keys):
        raise InputError("키는 글자만으로 된 단어여야 해요.")
    with connect() as con:
        return {"key": keys[0], "side": side, **branches(con, keys, side, limit=limit, offset=offset, noun_only=noun_only, min_zipf=min_zipf)}


TOP_N = 3


def _rank_in(con: sqlite3.Connection, keys: list[str], side: str, word_key: str, noun_only: bool) -> dict | None:
    """word_key 가 keys 의 side 쪽 가지 목록에서 몇 번째인가. 목록에 없으면 None."""
    ranked = _ranked(con, keys, side, noun_only, 0.0)
    pos = next((i for i, r in enumerate(ranked) if r[0] == word_key), None)
    if pos is None:
        return None
    _, part, link, _, source, display, zipf = ranked[pos]
    # 가지 목록의 주인(이 단어에서 part·연결요소를 뺀 나머지): head 면 앞부분, tail 이면 뒷부분
    cut = len(part) + len(link)
    piece = display[: len(display) - cut] if side == "head" else display[cut:]
    return {
        "side": side,
        "piece": piece[:1].upper() + piece[1:],
        "part": part,
        "link": link,
        "source": source,
        "rank": pos + 1,
        "total": len(ranked),
        "zipf": zipf,
        "topZipf": ranked[0][6],
        "top": [{"display": r[5], "zipf": r[6]} for r in ranked[:TOP_N]],
    }


def _parent_edges(con: sqlite3.Connection, word_key: str, side: str) -> list[str]:
    """word_key 를 가지로 가진 목록의 주인 키들(side 쪽). 3요소 이상 합성어는 둘로 묶여 저장돼 있어서(arbeitslos + versicherung)
    첫·끝 요소 자신이 아니라 그 요소를 품은 더 긴 덩어리가 주인일 수 있다."""
    return [r[0] for r in con.execute("select distinct parent from edge where child = ? and side = ?", (word_key, side)).fetchall()]


def rank(raw: str, *, noun_only: bool = True) -> dict:
    """진단한 합성어가 요소마다의 트리 가지 목록에서 얼마나 흔한가(메인 화면의 블록 클릭용).
    요소마다 head(이 요소 뒤에 나머지가 붙는 목록에서의 순위)와 tail(이 요소 앞에 나머지가 붙는 목록에서의 순위)을 준다.
    요소 자신이 목록의 주인이 아니면(3요소 이상), 이 단어를 가지로 가진 목록 중 그 요소로 시작(head)·끝나는(tail) 덩어리의 목록을 쓴다."""
    sp = split_input(normalize(raw))
    word_key = sp.word.lower()
    with connect() as con:
        row = con.execute("select zipf from node where key = ?", (word_key,)).fetchone()
        parents = {side: _parent_edges(con, word_key, side) for side in SIDES}
        elements = []
        for text in sp.parts:
            keys = present_keys(con, element_keys(text))
            out = {"text": text, "keys": keys}
            for side in SIDES:
                found = _rank_in(con, keys, side, word_key, noun_only)
                if found is None:
                    for p in parents[side]:
                        holds = any(p.startswith(k) if side == "head" else p.endswith(k) for k in keys)
                        if p not in keys and holds:
                            found = _rank_in(con, [p], side, word_key, noun_only)
                            if found:
                                break
                if found:
                    found["exact"] = found["piece"].lower() == text.lower()
                out[side] = found
            elements.append(out)
    return {"word": sp.word, "wordKey": word_key, "status": sp.status, "known": row is not None, "zipf": row[0] if row else 0.0, "elements": elements}


def health() -> dict:
    if not DB.exists():
        return {"ok": True, "index": False}
    with connect() as con:
        meta = dict(con.execute("select key, value from meta where key in ('built_at', 'nodes', 'edges')").fetchall())
    return {"ok": True, "index": True, "builtAt": meta.get("built_at"), "nodes": int(meta.get("nodes", 0)), "edges": int(meta.get("edges", 0))}
