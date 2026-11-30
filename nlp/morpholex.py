"""영어 단어 분해: MorphoLex-en (Sánchez-Gutiérrez et al. 2018, CC BY-NC-SA 4.0).

영어 트리(tree_en/)를 만들 때 함께 저장한 분해 원문(tree_en/tree_en.sqlite 의 segm 표)을 읽는다.
  transportation  {<trans<(port)}>ion>   → trans + port + -ion          (한 단위)
  biology         {(bio)(log)>y>}        → bio + log + -y               (한 단위: 중괄호 하나 = 낱말 하나)
  rainbow         {(rain)}{(bow)}        → rain | bow                   (두 단위: 중괄호 묶음마다 낱말 하나)
  unhappiness     <un<{(happy)}>ness>    → un + happy + -ness
어근은 MorphoLex 가 원형으로 맞춰 둔 것이다(import = in + port). 그래서 형태소의 글자는 철자 그대로가 아니라 이 원형이다.
인덱스가 없거나 단어가 없으면 None 을 돌려주고, 부르는 쪽(targets.decompose_en)이 기존 규칙으로 나눈다.
"""

from __future__ import annotations

import re
import sqlite3
from functools import lru_cache
from pathlib import Path

from units import Morpheme, Unit

DB = Path(__file__).resolve().parents[1] / "tree_en" / "tree_en.sqlite"
TOKEN = re.compile(r"[{}]|<([a-z']+)<|\(([a-z']+)\)|>([a-z']+)>")


@lru_cache(maxsize=1)
def _connect() -> sqlite3.Connection | None:
    if not DB.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        con.execute("select 1 from segm limit 1")
        return con
    except sqlite3.Error:
        return None


@lru_cache(maxsize=20_000)
def segm_of(word: str) -> str | None:
    con = _connect()
    if con is None:
        return None
    row = con.execute("select segm from segm where form = ?", (word.lower(),)).fetchone()
    return row[0] if row else None


def parse(segm: str) -> list[tuple[str, str, int]] | None:
    """분해 원문 → [(종류 pre/root/suf, 글자, 중괄호 묶음 번호 — 밖이면 -1)]"""
    out: list[tuple[str, str, int]] = []
    depth, group, pos = 0, -1, 0
    for m in TOKEN.finditer(segm):
        if segm[pos : m.start()].strip():
            return None
        pos = m.end()
        t = m.group(0)
        if t == "{":
            depth += 1
            group += 1
        elif t == "}":
            depth -= 1
        else:
            kind = "pre" if m.group(1) else "root" if m.group(2) else "suf"
            out.append((kind, m.group(1) or m.group(2) or m.group(3), group if depth > 0 else -1))
    if segm[pos:].strip() or not out or any("'" in x[1] for x in out):
        return None
    return out


def _morpheme(kind: str, text: str) -> Morpheme:
    if kind == "suf":
        return Morpheme(f"-{text}", f"-{text}", role="suffix", origin="native", lang="en")
    return Morpheme(text, text, role="prefix" if kind == "pre" else "root", origin="native", lang="en")


def units_of(word: str) -> list[Unit] | None:
    """한 낱말의 단위들. MorphoLex 에 없으면 None."""
    segm = segm_of(word)
    parsed = parse(segm) if segm else None
    if not parsed:
        return None
    if len(parsed) == 1:  # 더 쪼개지지 않는 낱말은 철자 그대로 한 형태소
        return [Unit(word, [Morpheme(word, word, role="root", origin="native", lang="en")])]
    groups = sorted({g for _, _, g in parsed if g >= 0})
    if len(groups) <= 1:
        return [Unit(word, [_morpheme(k, t) for k, t, _ in parsed])]
    # 중괄호 묶음이 여럿(합성어)이면 묶음마다 단위 하나. 묶음 밖의 접두사는 첫 단위에, 접미사는 마지막 단위에 붙인다
    first, last = groups[0], groups[-1]
    buckets: dict[int, list[Morpheme]] = {g: [] for g in groups}
    for kind, text, g in parsed:
        target = g if g >= 0 else (first if kind == "pre" else last)
        buckets[target].append(_morpheme(kind, text))
    return [Unit("".join(m.surface.strip("-") for m in ms), ms) for ms in buckets.values()]
