"""정답 쪽: "이 꼴이 실제 독일어 단어인가"를 **독립 사전**으로 답한다.

여기서는 시스템 자원(wordfreq · HanTa · nlp/lexicon.sqlite · 분해기)을 **가져오지 않는다**. 평가가 순환하지 않게 하는 경계다.

출처 넷(verify/README.md 에 라이선스):
  H  Hunspell de_DE_frami (igerman98 기반 철자 사전, 사람이 관리). 합성 규칙이 있어 사전에 없는 합성어도 일부 받는다.
  W  독일어판 Wiktionary 표제어 + 굴절형 (nlp/data/de.parquet, kaikki/wiktextract)
  D  DErivBase v2.0 표제어 (명사·동사·형용사, 말뭉치에서 뽑은 것)
  E  영어판 Wiktionary 의 독일어 낱말 (CompoundPiece 에 실린 낱말과 구성요소)

요소 라벨 (출처 넷 중 몇이 받는가):
  real      둘 이상이 받는다. 마지막 요소(핵어)는 둘 이상이 **명사로** 받아야 한다(메인 화면이 명사만 진단하므로 핵어는 명사다).
  nonword   하나도 받지 않는다.
  notnoun   (핵어만) 실제 낱말이지만(둘 이상) 명사로 받는 출처가 없다: Wie|der 의 der.
  uncertain 그 밖(하나만 받음 등). 주 지표에서 빼고 따로 보고한다.
분해 라벨: 요소가 모두 real 이면 pos, nonword·notnoun 이 하나라도 있으면 neg, 그 밖은 unc.
"""

from __future__ import annotations

import csv
import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from forms import LINK_ENDINGS, candidates  # noqa: E402

DATA = HERE / "data"
ROOT = HERE.parent
WORD_RE = re.compile(r"^[A-Za-zÄÖÜäöüß]{2,}$")
SOURCES = ("H", "W", "D", "E")


def _cap(w: str) -> str:
    return w[:1].upper() + w[1:]


def load_wiktionary() -> tuple[set[str], set[str]]:
    """독일어판 Wiktionary 의 (모든 꼴, 명사 꼴): 표제어와 굴절형(한 낱말짜리만), 소문자. 처음 한 번 parquet 에서 뽑아 data/cache 에 적어 둔다."""
    cache_all, cache_noun = DATA / "cache" / "wikt_forms.txt", DATA / "cache" / "wikt_noun_forms.txt"
    if cache_all.exists() and cache_noun.exists():
        read = lambda p: set(p.read_text(encoding="utf-8").split("\n")) - {""}  # noqa: E731
        return read(cache_all), read(cache_noun)
    import pyarrow.parquet as pq

    table = pq.read_table(ROOT / "nlp" / "data" / "de.parquet", columns=["word", "pos", "inflection_forms"])
    forms: set[str] = set()
    nouns: set[str] = set()
    for word, pos, infl in zip(table.column("word").to_pylist(), table.column("pos").to_pylist(), table.column("inflection_forms").to_pylist()):
        is_noun = "noun" in (pos or [])
        for f in [word, *[x["form"] for x in (infl or [])]]:
            if f and WORD_RE.match(f):
                forms.add(f.lower())
                if is_noun and f[:1].isupper():
                    nouns.add(f.lower())
    cache_all.parent.mkdir(parents=True, exist_ok=True)
    cache_all.write_text("\n".join(sorted(forms)), encoding="utf-8")
    cache_noun.write_text("\n".join(sorted(nouns)), encoding="utf-8")
    return forms, nouns


def load_derivbase() -> tuple[set[str], set[str]]:
    forms: set[str] = set()
    nouns: set[str] = set()
    path = DATA / "derivbase" / "derivbase" / "DErivBase-v2.0-families.txt"
    with path.open(encoding="utf-8") as f:
        for line in f:
            for tok in line.split():
                lemma, _, tag = tok.rpartition("_")
                if WORD_RE.match(lemma):
                    forms.add(lemma.lower())
                    if tag.startswith("N"):
                        nouns.add(lemma.lower())
    return forms, nouns


def read_compoundpiece() -> list[dict]:
    """CompoundPiece 의 독일어 행(train + valid). 열: word, norm, segmentation, type(positive|negative)."""
    rows: list[dict] = []
    for name in ("train", "valid"):
        with (DATA / "compoundpiece" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
            rows += [r for r in csv.DictReader(f) if r["lang"] == "de"]
    return rows


def load_enwiktionary(rows: list[dict] | None = None) -> tuple[set[str], set[str]]:
    forms: set[str] = set()
    nouns: set[str] = set()
    for r in rows if rows is not None else read_compoundpiece():
        for w in [r["word"], *(r["norm"].split("-") if r["type"] == "positive" else [])]:
            if w and WORD_RE.match(w):
                forms.add(w.lower())
                if w[:1].isupper():
                    nouns.add(w.lower())
    return forms, nouns


def label_of(accept: dict, noun: dict, final: bool, sources: tuple[str, ...] = SOURCES, need: int = 2, noun_check: bool = True) -> str:
    """출처별 수락 여부 → 요소 라벨. sources · need · noun_check 를 바꾸면 '정답을 다르게 정했다면'의 라벨이 된다(점검용)."""
    n = sum(1 for s in sources if accept[s])
    if not final or not noun_check:
        return "real" if n >= need else "nonword" if n == 0 else "uncertain"
    n_noun = sum(1 for s in sources if noun[s])
    return "real" if n_noun >= need else "nonword" if n == 0 else "notnoun" if n >= need and n_noun == 0 else "uncertain"


def split_label(labels: list[str]) -> str:
    """요소 라벨들 → 분해 라벨: pos(모두 real) | neg(nonword·notnoun 이 있음) | unc."""
    if any(l in ("nonword", "notnoun") for l in labels):
        return "neg"
    return "pos" if all(l == "real" for l in labels) else "unc"


class Gold:
    def __init__(self) -> None:
        from spylls.hunspell import Dictionary

        self.hunspell = Dictionary.from_files(str(DATA / "hunspell-de" / "de_DE_frami"))
        self.wikt, self.wikt_n = load_wiktionary()
        self.derivbase, self.derivbase_n = load_derivbase()
        self.enwikt, self.enwikt_n = load_enwiktionary()

    @lru_cache(maxsize=None)  # noqa: B019 — 평가 한 번 도는 동안만 산다
    def _h(self, form: str) -> bool:
        try:
            return bool(self.hunspell.lookup(form))
        except Exception:  # noqa: BLE001
            return False

    def votes(self, low: str) -> dict[str, bool]:
        """소문자 꼴 하나를 출처마다 실제 낱말로 받는가."""
        return {"H": self._h(low) or self._h(_cap(low)), "W": low in self.wikt, "D": low in self.derivbase, "E": low in self.enwikt}

    def noun_votes(self, low: str) -> dict[str, bool]:
        """명사로 받는가. Hunspell 은 품사가 없어서 '대문자로만 받는 꼴'을 명사로 본다."""
        return {"H": self._h(_cap(low)) and not self._h(low), "W": low in self.wikt_n, "D": low in self.derivbase_n, "E": low in self.enwikt_n}

    def element(self, text: str, final: bool, link: str = "") -> dict:
        """합성어 요소(표면형) → 출처별 수락 여부와 라벨. 시스템이 준 기본형은 쓰지 않고 표면형·연결요소와 형태 규칙(forms.py)만 쓴다."""
        accept = {s: "" for s in SOURCES}
        noun = {s: False for s in SOURCES}
        for form, _kind in candidates(text, None, final, link):
            for s, ok in self.votes(form).items():
                if ok and not accept[s]:
                    accept[s] = form
            if final:
                for s, ok in self.noun_votes(form).items():
                    noun[s] = noun[s] or ok
        return {"text": text, "final": final, "via": accept, "noun": noun, "label": label_of(accept, noun, final)}

    def word_votes(self, word: str) -> int:
        """낱말 통째로 몇 출처가 받는가 (어간 규칙 없이)."""
        return sum(self.votes(word.lower()).values())

    def segmentable(self, word: str) -> bool:
        """낱말을 '목록 출처(W·D·E) 중 하나라도 받는 조각' 둘 이상으로 나눌 수 있는가 (연결요소 허용, 조각은 3글자 이상).
        없는 말(pseudo)을 만들 때, 다른 경계로는 실제 단어들로 읽히는 것을 걸러내는 데 쓴다. 느슨하게(하나만 받아도) 잡아서 음성을 깨끗하게 한다.
        Hunspell 은 여기서 조각마다 부르지 않는다(없는 조각을 물으면 합성 규칙을 다 따져 보느라 느리다). Hunspell 의 합성 판단은 word_votes 가 낱말 통째로 한 번 본다."""
        low = word.lower()
        n = len(low)
        known = lambda f: f in self.wikt or f in self.derivbase or f in self.enwikt  # noqa: E731

        @lru_cache(maxsize=None)
        def ok(i: int, first: bool) -> bool:
            """low[i:] 를 조각들로 채울 수 있는가 (first: 아직 조각을 하나도 못 놓았다)."""
            for j in range(i + 3, n + 1):
                piece = low[i:j]
                if j == n:
                    if not first and known(piece):
                        return True
                    continue
                if not (known(piece) or known(piece + "e") or known(piece + "en") or known(piece + "n")):
                    continue
                for link in ("", *LINK_ENDINGS):
                    if low.startswith(link, j) and n - (j + len(link)) >= 3 and ok(j + len(link), False):
                        return True
            return False

        return ok(0, True)
