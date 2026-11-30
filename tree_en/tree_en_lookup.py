"""영어 단어 가지치기 트리 조회 로직 (독일어 tree/tree_lookup.py 의 영어판). 응답 모양은 독일어와 같아서 화면을 같이 쓴다.

  tree(word)      입력 단어를 MorphoLex 형태소로 나누고(trans- | port | -ion), 형태소마다 좌우 가지의 첫 쪽을 준다.
                  단어가 아니라 형태소를 넣어도 된다(spect, trans, -ion …).
  branches(key)   카드 하나를 눌렀을 때 그 아래 한 단계.
"""

from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from wordfreq import zipf_frequency

HERE = Path(__file__).resolve().parent
DB = Path(os.environ.get("TREE_EN_DB", HERE / "tree_en.sqlite"))
INPUT = re.compile(r"-?[a-z]{1,40}-?")
KEY = re.compile(r"-?[a-z]+(?:\+[a-z]+)*-?")
SIDES = ("head", "tail")


class InputError(ValueError):
    """입력이 한 단어(글자만)가 아니다."""


class IndexMissing(RuntimeError):
    """tree_en.sqlite 가 없다."""


@contextmanager
def connect():
    if not DB.exists():
        raise IndexMissing("영어 트리 인덱스(tree_en/tree_en.sqlite)가 없어요. 'python tree_en/build_en_index.py' 로 먼저 만들어 주세요.")
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    try:
        yield con
    finally:
        con.close()


def child_counts(con: sqlite3.Connection, children: list[str], min_zipf: float) -> dict[str, dict[str, int]]:
    if not children:
        return {}
    marks = ",".join("?" * len(children))
    extra, args = (" and n.zipf >= ?", [min_zipf]) if min_zipf > 0 else ("", [])
    rows = con.execute(
        f"select e.parent, e.side, count(*) from edge e join node n on n.key = e.child where e.parent in ({marks}){extra} group by e.parent, e.side",
        [*children, *args],
    ).fetchall()
    out = {c: {"head": 0, "tail": 0} for c in children}
    for parent, side, n in rows:
        out[parent][side] = n
    return out


def branches(con: sqlite3.Connection, key: str, side: str, *, limit: int = 30, offset: int = 0, min_zipf: float = 0.0) -> dict:
    """key 가 앞(head)/뒤(tail) 직접 성분인 말들. 빈도 높은 순."""
    extra, args = (" and n.zipf >= ?", [min_zipf]) if min_zipf > 0 else ("", [])
    rows = con.execute(
        f"select e.child, e.part, e.link, e.via, e.source, n.display, n.zipf from edge e join node n on n.key = e.child "
        f"where e.parent = ? and e.side = ?{extra}",
        [key, side, *args],
    ).fetchall()
    ranked = sorted(rows, key=lambda r: (-r[6], r[0]))
    page = ranked[offset : offset + limit]
    more = child_counts(con, [r[0] for r in page], min_zipf)
    items = [
        {"key": k, "display": display, "part": part, "link": link, "via": via, "source": source, "zipf": zipf, "more": more[k]}
        for k, part, link, via, source, display, zipf in page
    ]
    return {"total": len(ranked), "offset": offset, "items": items}


def find_key(con: sqlite3.Connection, w: str) -> str | None:
    """입력을 노드 키로: 단어 철자 → 그대로의 키(spect, -ion, trans-) → 접두사(trans) → 접미사(ion)."""
    row = con.execute("select key from form where form = ?", (w,)).fetchone()
    if row:
        return row[0]
    bare = w.strip("-")
    for k in (w, bare, f"{bare}-", f"-{bare}"):
        if con.execute("select 1 from node where key = ?", (k,)).fetchone():
            return k
    return None


def element(con: sqlite3.Connection, key: str, limit: int, min_zipf: float) -> dict:
    row = con.execute("select display, zipf from node where key = ?", (key,)).fetchone()
    display, zipf = row if row else (key, round(zipf_frequency(key.strip("-"), "en"), 2))
    head = branches(con, key, "head", limit=limit, min_zipf=min_zipf)
    tail = branches(con, key, "tail", limit=limit, min_zipf=min_zipf)
    return {"text": display, "key": key, "keys": [key], "zipf": zipf, "known": zipf > 0 or head["total"] + tail["total"] > 0, "head": head, "tail": tail}


def tree(raw: str, *, limit: int = 30, min_zipf: float = 0.0) -> dict:
    w = raw.strip().lower()
    if not INPUT.fullmatch(w):
        raise InputError("영어 단어(또는 형태소) 하나를 글자만으로 입력해 주세요. (1~40자, 공백·숫자는 안 돼요)")
    with connect() as con:
        key = find_key(con, w)
        parts = [key] if key else [w]
        if key:
            row = con.execute("select parts from elements where key = ?", (key,)).fetchone()
            if row and len(row[0].split()) > 1:
                parts = row[0].split()
        word = con.execute("select display from node where key = ?", (key,)).fetchone()[0] if key else w
        elements = [element(con, p, limit, min_zipf) for p in parts]
    return {
        "input": raw.strip(),
        "word": word,
        "wordKey": key or w,
        "status": "compound" if len(parts) > 1 else "single",
        "links": [""] * (len(parts) - 1),
        "elements": elements,
    }


def branches_of(key: str, side: str, *, limit: int = 30, offset: int = 0, min_zipf: float = 0.0) -> dict:
    if side not in SIDES:
        raise InputError("side 는 head 또는 tail 이어야 해요.")
    key = key.strip().lower()
    if not KEY.fullmatch(key):
        raise InputError("키가 올바르지 않아요.")
    with connect() as con:
        return {"key": key, "side": side, **branches(con, key, side, limit=limit, offset=offset, min_zipf=min_zipf)}


def health() -> dict:
    if not DB.exists():
        return {"ok": True, "index": False}
    with connect() as con:
        meta = dict(con.execute("select key, value from meta where key in ('built_at', 'nodes', 'edges')").fetchall())
    return {"ok": True, "index": True, "builtAt": meta.get("built_at"), "nodes": int(meta.get("nodes", 0)), "edges": int(meta.get("edges", 0))}
