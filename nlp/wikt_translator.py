"""번역기 어댑터: 독일어판 Wiktionary 의 번역표를 먼저 보고, 없을 때만 다른 번역기(기본 GtxTranslator)를 쓴다.

- 대상은 '독일어 낱말 전체 → 영어 / 한국어' 번역(`lookup_main`)뿐이다. 영어·한국어를 따로 본다: 한국어는 사전에 있고
  영어는 없으면 한국어만 사전, 영어는 번역기로 간다. 요소별 조회(`lookup`, `lookup_pos`)는 지금까지처럼 번역기에 그대로 넘긴다
  (정렬 점수가 번역기의 후보 목록에 맞춰져 있어서).
- 자료는 `nlp/data/de.parquet`(독일어판 Wiktionary, `run.bat` 이 받아 둔다)의 `translations` 칸이다. 이 칸에서 영어·한국어만 뽑아
  `nlp/data/wikt_translations.sqlite` 로 한 번 만들어 둔다(수 초, parquet 이 바뀌면 다시 만든다). parquet·pyarrow 가 없으면
  조용히 꺼져서 번역기만 쓴다.
- 라이선스: 자료가 CC BY-SA 4.0 (README ‘자료와 출처’).
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 형 표시에만 쓴다
    from translator import Translator

log = logging.getLogger("nlp")

DATA = Path(__file__).resolve().parent / "data"
PARQUET = DATA / "de.parquet"
INDEX = DATA / "wikt_translations.sqlite"
LANGS = ("en", "ko")  # 사전을 먼저 보는 도착 언어
MAX_CANDIDATES = 6


def clean(raw: str | None) -> list[str]:
    """번역표 한 칸을 후보들로 가른다. 괄호 안 설명([..], (..))을 버리고 쉼표·세미콜론으로 나눈다.
    예: 'umbrella , (ugs, England) brolly' → ['umbrella', 'brolly']"""
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", raw or "")
    out: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[;,]", s):
        p = re.sub(r"\s+", " ", part).strip(" .:")
        if p and len(p) <= 60 and p.lower() not in seen:
            seen.add(p.lower())
            out.append(p)
    return out


def sense_no(raw: object) -> int:
    """sense_index('1', '2', '1, 2', '1a' …)의 첫 숫자. 없으면 맨 뒤."""
    m = re.match(r"\s*(\d+)", str(raw or ""))
    return int(m.group(1)) if m else 999


def _stamp(parquet: Path) -> str:
    st = parquet.stat()
    return f"{st.st_size}:{int(st.st_mtime)}"


def build_index(parquet: Path = PARQUET, out: Path = INDEX) -> bool:
    """parquet 의 번역표에서 영어·한국어만 뽑아 sqlite 로 쓴다. 만들었으면 True."""
    try:
        import pyarrow.parquet as pq
    except ImportError:
        log.warning("pyarrow 가 없어 Wiktionary 번역표를 만들지 못했어요(번역기만 사용).")
        return False
    if not parquet.exists():
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(str(tmp))
    try:
        db.execute("CREATE TABLE tr (word TEXT, lang TEXT, sense INTEGER, ord INTEGER, text TEXT)")
        db.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
        n = 0
        for batch in pq.ParquetFile(str(parquet)).iter_batches(batch_size=2000, columns=["word", "translations"]):
            rows: list[tuple] = []
            for r in batch.to_pylist():
                for t in r.get("translations") or []:
                    lang = t.get("lang_code")
                    if lang not in LANGS:
                        continue
                    for text in clean(t.get("word")):
                        n += 1
                        rows.append((r["word"], lang, sense_no(t.get("sense_index")), n, text))
            db.executemany("INSERT INTO tr VALUES (?,?,?,?,?)", rows)
        db.execute("CREATE INDEX tr_word ON tr (word, lang)")
        db.execute("INSERT INTO meta VALUES ('source', ?)", (_stamp(parquet),))
        db.commit()
    finally:
        db.close()
    os.replace(tmp, out)
    return True


def _fresh(parquet: Path, index: Path) -> bool:
    """색인이 있고, parquet 이 있다면 그 parquet 으로 만든 것인가."""
    if not index.exists():
        return False
    if not parquet.exists():
        return True
    try:
        db = sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True)
        try:
            row = db.execute("SELECT v FROM meta WHERE k='source'").fetchone()
        finally:
            db.close()
        return bool(row) and row[0] == _stamp(parquet)
    except sqlite3.Error:
        return False


class WiktFirstTranslator:
    """Translator 프로토콜을 그대로 만족하고(요소별 조회는 base 에 넘김), 낱말 전체 번역용 `lookup_main` 을 더 가진다."""

    def __init__(self, base: "Translator", parquet: Path = PARQUET, index: Path = INDEX):
        self._base = base
        self._db: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        try:
            if not _fresh(parquet, index):
                build_index(parquet, index)
            if index.exists():
                self._db = sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True, check_same_thread=False)
        except Exception as e:  # noqa: BLE001  사전이 없어도 서비스는 번역기로 돌아간다
            log.warning("Wiktionary 번역표를 열지 못했어요(번역기만 사용): %s", e)
            self._db = None

    @property
    def enabled(self) -> bool:
        return self._db is not None

    # ───────── Translator 프로토콜: 번역기에 그대로 ─────────

    def lookup(self, text: str, src: str, dst: str) -> list[str]:
        return self._base.lookup(text, src, dst)

    def lookup_pos(self, text: str, src: str, dst: str) -> dict[str, list[str]]:
        return self._base.lookup_pos(text, src, dst)

    # ───────── 낱말 전체 번역 ─────────

    def lookup_main(self, text: str, dst: str) -> list[str]:
        """독일어 낱말 → dst 번역 후보. 영어·한국어는 Wiktionary 에 있으면 그것(뜻 번호 순), 없으면 번역기."""
        return self.lookup_main_src(text, dst)[0]

    def lookup_main_src(self, text: str, dst: str) -> tuple[list[str], str]:
        """lookup_main 과 같되 출처도 돌려준다: 'wiktionary'(사전) 또는 'translator'(번역기)."""
        text = text.strip()
        if dst in LANGS and self._db is not None and text:
            hits = self._wikt(text, dst)
            if hits:
                return hits, "wiktionary"
        return self._base.lookup(text, "de", dst), "translator"

    def _wikt(self, text: str, lang: str) -> list[str]:
        keys: list[str] = []
        for k in (text, text[:1].upper() + text[1:], text.lower()):
            if k and k not in keys:
                keys.append(k)
        try:
            with self._lock:
                for k in keys:
                    rows = self._db.execute(  # type: ignore[union-attr]
                        "SELECT text FROM tr WHERE word=? AND lang=? ORDER BY sense, ord", (k, lang)
                    ).fetchall()
                    if rows:
                        seen: set[str] = set()
                        out = [r[0] for r in rows if not (r[0].lower() in seen or seen.add(r[0].lower()))]
                        return out[:MAX_CANDIDATES]
        except sqlite3.Error as e:
            log.warning("Wiktionary 번역표 조회 실패(번역기로 대신함): %s", e)
        return []
