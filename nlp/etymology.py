"""어원 대응표(etym_roots.tsv): 영어 대응어 안의 라틴어·그리스어 어근 → 원래 뜻.

번역기는 오늘날의 뜻만 알려 준다(major → wesentlich, Hauptfach). 그래서 Mehrheit ↔ majority 의 Mehr ↔ major 처럼
어원상 뜻이 같은 어근(라틴어 maior '더 큰')을 번역 근거로는 이어 주지 못한다. 이 표의 뜻을 영어 형태소의 '영어 뜻'에 더해서
독일어 요소의 영어 번역(Mehr → more)과 겹치면 뜻이 대응한다고 본다(align.py). 점수에서는 영어를 거쳐 확인한 짝(pivot)과 같은 강도다.

표는 AI 가 일반적인 어원 지식으로 만든 것이라 검증 전이다. 고칠 때는 표만 고치면 된다(코드 수정 불필요).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TABLE = Path(__file__).with_name("etym_roots.tsv")
LANG_KO = {"la": "라틴어", "grc": "그리스어"}
LANG_ABBR = {"la": "L.", "grc": "Gk."}


@dataclass(frozen=True)
class Etym:
    root: str
    lang: str  # la | grc
    etymon: str  # 원래 낱말 (maior)
    glosses: tuple[str, ...]  # 영어 뜻 (첫째가 대표)
    gloss_ko: str

    def note(self) -> str:
        """짝 설명에 붙이는 말: 어원: 라틴어 maior '더 큰'"""
        return f"어원: {LANG_KO.get(self.lang, self.lang)} {self.etymon} ‘{self.gloss_ko.split(',')[0].strip()}’"

    def short_gloss(self) -> str:
        """블록 아래 뜻풀이: greater (L. maior)"""
        return f"{self.glosses[0]} ({LANG_ABBR.get(self.lang, self.lang)} {self.etymon.split(' ')[0].rstrip(';,')})"


@lru_cache(maxsize=1)
def _table() -> dict[str, Etym]:
    out: dict[str, Etym] = {}
    if not TABLE.exists():
        return out
    lines = [l for l in TABLE.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for line in lines[1:]:  # 첫 줄은 열 이름
        cols = line.split("\t")
        if len(cols) < 5:
            continue
        root, lang, etymon, gloss_en, gloss_ko = (c.strip() for c in cols[:5])
        glosses = tuple(g.strip().lower() for g in gloss_en.split(",") if g.strip())
        if root and glosses:
            out[root.lower()] = Etym(root.lower(), lang, etymon, glosses, gloss_ko)
    return out


def etym_of(root: str) -> Etym | None:
    """영어 형태소(어근 표기)의 어원. 표에 없으면 None."""
    return _table().get(root.strip().lower()) if root else None
