"""합성어 판정: 입력한 낱말이 정말 합성어인가. 먼저 고유명사인지, 전철(ab- · ver- …)이나 접미사(-ung · -heit …)를 떼면 별도의 단어 한 개가 남는 파생어인지를 보고(3단계),
그렇다면 '합성어 아님'이다. 아니면 페이지가 낸 분해의 요소가 모두 실제 독일어 단어이고 마지막 요소(핵어)가 명사이며,
글자 통계로만 경계를 찾은 분해라면 낱말 전체 검사(짧은 요소가 우연히 단어처럼 잘린 것은 아닌가)도 통과해야 한다.

**시스템 쪽 자원만 쓴다**: 기존 분해기(nlp/compound.split_word), HanTa 형태 분석기, 합성어 사전(nlp/lexicon.sqlite, 독일어판 Wiktionary 어원), wordfreq 빈도,
독일어판 Wiktionary 의 어원란 · 음절 나눔(verify/wikt.py. 정답에 쓰는 morph_type 칸과 표제어 여부는 읽지 않는다).
정답을 만드는 독립 사전(Hunspell · Wiktionary 표제어 · DErivBase · 영어판 Wiktionary, gold.py)은 여기서 읽지 않는다. 그래야 평가(run_eval.py)가 순환하지 않는다.

여기서는 낱말마다 특징을 모으고(proper · derivation · 요소별 features), 규칙(rule.py)으로 판정한다(judge).
  ok    분해기가 합성어 경계를 찾았고, 요소가 모두 실제 단어이고, 핵어가 명사 꼴이고, 낱말 전체 검사를 통과했다. 고유명사도 파생어도 아니다.
  bad   proper     고유명사 (분석기가 낱말 전체를 이름으로 안다)
        prefix     전철로 시작하고 그 뒤가 별도의 단어 한 개 (Abfahrt = ab + Fahrt)
        suffix     접미사로 끝나고 그 앞이 별도의 단어 한 개 (Abtreibung = abtreib(en) + ung)
        element    분해기가 경계를 찾았지만 요소 중 실제 단어가 아닌 것이 있다
        head       핵어가 명사가 아니다
        short      글자 통계로 찾은 경계인데 짧은 요소가 다른 합성어에 쓰인 적이 없다 (낱말 빈도 검사 frequent 는 꺼 두었다: rule.py)
        typo       (5단계, 2026-12-08) 위를 모두 통과했지만 낱말 자체가 말뭉치에도 합성어 사전에도 없고, 글자 하나만 다른 낱말이 말뭉치에 있다 → 오타로 보인다.
                   나눌 자리 찾기(scan)로 나온 분해에만 건다. 이웃은 verify/typo.py 가 wordfreq 에서 찾는다 (rule.typo_reason)
        loan       (6단계, 2026-12-08) 독일어판 Wiktionary 의 어원란이 차용어라고 적었다 → 외래어. 분해가 없는 낱말에도 붙는다. 고유명사 판정만 그대로 둔다 (verify/wikt.py, rule.is_loan)
        syllable   (6단계) '합성어 맞음'인 분해의 나눈 자리가 사전의 음절 나눔에 없는 자리이고, 음절 경계에서만 다시 나눠도(scan.find_split) 통과하는 분해가 없다.
                   다시 나눠 통과하면 그 분해로 바꾸고 ok 로 둔다 (resplit = True, first_split = 처음 분해). 합성어 사전에 통째로 있는 낱말은 조회하지 않는다 (_lookup)
  4단계(2026-12-08): 분해기가 나눌 자리를 못 찾은 낱말(simplex · unknown · unverified)은 verify/scan.py 가 가를 수 있는 모든 자리를 시도해서, 조각이 모두 실제 단어이고
        핵어가 명사이며 짧은 조각 검사를 통과하는 분해가 있으면 ok 로 본다 (route = scan, status = compound).
  none  판정할 분해가 없다: 합성어 경계가 없는 낱말(simplex · derived), 경계를 못 찾았고 낱말도 말뭉치에 없음(unknown: 없는 말이거나
        분해기가 모르는 드문 합성어), 분해기의 조각을 입력 철자에 맞추지 못함(unverified). 분해가 없는 것을 '부적절'이라 부르지 않는다.
  합성어 사전(Wiktionary 어원)이 합성어로 적어 둔 낱말(listed)은 전철·접미사 파생 판정보다 사전을 따른다 (rule.derived_reason 의 lexicon_wins). 고유명사는 그렇지 않다.
"""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (str(HERE), str(HERE.parent / "nlp")):  # 기존 nlp 모듈을 읽기 전용으로 가져온다 (python -I 로 돌려도 되게 경로를 직접 넣는다)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lexicon  # noqa: E402
from boundary import boundary_walk  # noqa: E402
from compound import split_word  # noqa: E402
from compound_split import char_split  # noqa: E402
from forms import candidates  # noqa: E402
from german import _hanta_split, _tagger, cap, zipf  # noqa: E402
from pipeline import _is_noun, normalize_input  # noqa: E402
import wikt as _wikt  # noqa: E402
from rule import DEFAULT, LP_KNOWN, MIN_BASE, PREFIXES, SUFFIXES, derived_reason, head_is_noun, is_loan, is_real, near_hint, syllable_fit, typo_reason, weak_short, whole_ok  # noqa: E402
from typo import neighbors as _neighbors  # noqa: E402
from typo import summarize as _summarize  # noqa: E402

NON_CONTENT = ("XY", "NE", "FM")  # 비단어 · 고유명사 · 외국어
DIRECT = ("surface", "lemma", "surface+link")


@lru_cache(maxsize=1)
def _constituents() -> tuple[dict[str, frozenset[str]], dict[str, frozenset[str]], dict[str, frozenset[str]]]:
    """합성어 사전의 구성요소(표면형·기본형, 소문자) → 그 요소가 들어간 합성어들.
    (어원 분석에서 온 줄만, 모든 줄, 어원 분석에서 합성명사의 마지막 요소였던 것). 사전이 꺼져 있으면 빈 표.

    사전의 줄은 두 가지다. source = etymology 는 Wiktionary 어원란에 사람이 적은 구성요소이고, derived-list 는 파생어 목록의 낱말에서
    표제어를 떼어 낸 나머지라서 낱말이 아닌 조각(kind|isch, Milch|Ner)이 섞여 있다. 그래서 '실제 단어'의 근거로는 앞의 것만 쓴다."""
    if not lexicon.available():
        return {}, {}, {}
    con = sqlite3.connect(lexicon.DB_PATH)
    etym: dict[str, set[str]] = {}
    every: dict[str, set[str]] = {}
    heads: dict[str, set[str]] = {}
    for word, surfaces, lemmas, source in con.execute("SELECT word, surfaces, lemmas, source FROM compound"):
        ss, ls = surfaces.lower().split("|"), lemmas.lower().split("|")
        for part in {*ss, *ls}:
            every.setdefault(part, set()).add(word.lower())
            if source == "etymology":
                etym.setdefault(part, set()).add(word.lower())
        if source == "etymology" and word[:1].isupper():  # 대문자로 시작하는 표제어 = 명사
            for part in {ss[-1], ls[-1]}:
                heads.setdefault(part, set()).add(word.lower())
    con.close()
    freeze = lambda t: {k: frozenset(v) for k, v in t.items()}  # noqa: E731
    return freeze(etym), freeze(every), freeze(heads)


@lru_cache(maxsize=200_000)
def _readings(form: str) -> tuple[tuple[str, float], ...]:
    """HanTa 가 이 꼴에 주는 품사 읽기들 (그럴듯한 순서)과 로그확률."""
    try:
        return tuple((str(tag), float(lp)) for tag, lp in _tagger.tag_word(form))
    except Exception:  # noqa: BLE001
        return ()


def _reading(form: str) -> tuple[str, float]:
    """가장 그럴듯한 읽기 하나."""
    r = _readings(form)
    return r[0] if r else ("", -99.0)


_AFFIXES = frozenset(a for group in PREFIXES.values() for a in group)


def _listed_compound(form: str) -> bool:
    """합성어 사전(Wiktionary)이 이 꼴을 합성어로 적어 두었는가. 첫 구성요소가 전철인 줄(ver|walten)은 파생이라서 합성어로 세지 않는다.
    분석기는 합성 동사를 쪼개지 못해서(staubsaugen 을 한 단어로 읽는다) 이 사전으로 보완한다. 사전이 꺼져 있으면 항상 False."""
    entry = lexicon.lookup_compound(form) or lexicon.lookup_compound(cap(form))
    return bool(entry) and entry.surfaces[0].lower() not in _AFFIXES


def _known(form: str) -> bool:
    """분석기가 이 꼴(소문자 또는 대문자로 시작)을 내용어로 아는가."""
    return any(not tag.startswith(NON_CONTENT) and lp >= LP_KNOWN for v in dict.fromkeys((form.lower(), cap(form))) for tag, lp in _readings(v))


def _compound_inside(form: str) -> bool:
    """분석기가 쪼개지 못하는 합성 동사·명사(staubsaugen · wäschetrocknen · panikmachen)를 글자 통계(CharSplit)로 알아본다:
    가장 그럴듯한 경계가 가르는 두 조각이 모두 4글자 이상이고 분석기가 아는 낱말이면 합성어로 본다 (ab|treiben · ver|walten 은 앞 조각이 짧아서 아니다)."""
    try:
        cands = char_split.split_compound(cap(form))
    except Exception:  # noqa: BLE001
        return False
    if not cands:
        return False
    _, a, b = cands[0]
    return len(a) >= 4 and len(b) >= 4 and (a + b).lower() == form.lower() and _known(a) and _known(b)


@lru_cache(maxsize=200_000)
def _single_word(base: str) -> str:
    """base 가 별도의 단어 '한 개'로 존재하면 그 꼴(동사 어간이면 어간 + en · n 까지 찾는다), 아니면 ''.
    분석기가 아는 내용어(이름·외국어·비단어가 아님, 로그확률 LP_KNOWN 이상)이고, 분석기가 스스로 둘 이상으로 쪼개지 않고
    (전철 · 접미사 · 연결요소는 세지 않는다: abtreiben = ab + treib + en 은 한 단어), 합성어 사전에 합성어로 올라 있지 않고,
    글자 통계로도 4글자 이상의 두 낱말로 갈리지 않는 꼴이다 (_compound_inside). 분석기가 준 기본형이 떼어 낸 꼴과 같아야 한다 (어형이 변한 꼴이 아니다)."""
    if len(base) < MIN_BASE:
        return ""
    forms = (base, base + "en") + ((base + "n",) if base.endswith(("el", "er")) else ())  # 동사 부정형: 어간 + en (wandern · sammeln 처럼 el · er 로 끝나는 어간은 + n)
    if any(_listed_compound(f) for f in forms):  # 어간 꼴(staubsaug)이 아니라 부정형(staubsaugen)이 사전에 있어도 합성어로 본다
        return ""
    for form in forms:
        for variant in dict.fromkeys((form.lower(), cap(form))):
            if not any(not tag.startswith(NON_CONTENT) and lp >= LP_KNOWN for tag, lp in _readings(variant)):
                continue
            try:
                lemma, parts, _ = _tagger.analyze(variant, taglevel=3)
            except Exception:  # noqa: BLE001
                continue
            if lemma != base.lower():  # 어형이 변한 꼴을 걸러 낸다: deckste(→ deck) · nichtse(→ nichts) 는 Deckstein · Nichtsein 의 -in 앞이 아니다
                continue
            if sum(1 for _, pos in parts if not pos.startswith(("FUGE", "SUF", "PREF", "PTKVZ"))) == 1 and not _compound_inside(variant):
                return variant
    return ""


def _derivation(word: str) -> list[dict]:
    """낱말이 전철로 시작하거나 접미사로 끝나고, 떼고 남은 꼴이 별도의 단어 한 개인 경우를 모두 모은다 → [{kind: insep | sep | suffix, affix, base}].
    걸러 내는 일은 rule.derived_reason 이 한다 (어떤 종류를 '파생어'로 볼지는 규칙의 몫)."""
    low = word.lower()
    found: list[dict] = []
    for kind, affixes in PREFIXES.items():
        for affix in sorted(affixes, key=len, reverse=True):
            if low.startswith(affix) and len(low) - len(affix) >= MIN_BASE and (base := _single_word(low[len(affix):])):
                found.append({"kind": kind, "affix": affix, "base": base})
    for affix in sorted(SUFFIXES, key=len, reverse=True):
        if low.endswith(affix) and len(low) - len(affix) >= MIN_BASE and (base := _single_word(low[: -len(affix)])):
            found.append({"kind": "suffix", "affix": affix, "base": base})
    return found


def _is_proper(word: str) -> bool:
    """분석기가 낱말 전체를 이름(NE)으로 가장 그럴듯하게 읽고, 그 꼴을 아는가."""
    reads = _readings(word)
    return bool(reads) and reads[0][0].startswith("NE") and reads[0][1] >= LP_KNOWN


@dataclass
class Element:
    text: str  # 입력 철자에서 잘라 낸 요소 (연결요소 제외)
    lemma: str  # 분해기가 준 기본형 (없으면 text)
    final: bool  # 마지막 요소(핵어)인가
    link: str  # 이 요소 뒤에 낀 연결요소 ('' = 없음)
    n: int  # 글자 수
    z: float  # 후보 꼴 중 가장 높은 빈도 지수
    z_form: str
    content_lp: float | None  # 분석기가 내용어로 읽은 후보 중 가장 높은 로그확률 (없으면 None)
    content_tag: str
    content_form: str
    name_lp: float | None  # 분석기가 이름(NE)으로 읽은 직접 꼴의 로그확률
    prod: int  # 이 요소가 구성요소로 들어간 다른 합성어 수 (합성어 사전의 어원 분석)
    prod_all: int  # 같은 수를 파생어 목록에서 온 줄까지 넣어 센 것 (비교용)
    head_tag: str  # (핵어) 대문자로 쓴 요소의 첫 품사
    noun_lp: float | None  # (핵어) 대문자로 쓴 요소의 명사(NN…) 읽기 중 가장 높은 로그확률
    prod_head: int  # 이 요소가 마지막 요소로 들어간 다른 합성명사 수 (합성어 사전의 어원 분석)
    real: bool = False
    why: str = ""  # analyzer | compounds | name | corpus | ''
    head_ok: bool = True  # 핵어가 명사 꼴인가 (핵어가 아니면 True)
    short_weak: bool = False  # 낱말 전체 검사(short)에 걸린 요소: 짧은데 다른 합성어에서 쓰인 적이 거의 없다


def features(text: str, lemma: str, final: bool, link: str, word: str) -> Element:
    cands = candidates(text, lemma, final, link)
    zs = [(zipf(f), f) for f, _ in cands]
    z, z_form = max(zs, key=lambda x: x[0])
    content: tuple[float, str, str] | None = None
    name_lp: float | None = None
    for form, kind in cands:
        for variant in (cap(form), form):
            tag, lp = _reading(variant)
            if not tag:
                continue
            if tag.startswith("NE"):
                if kind in DIRECT and (name_lp is None or lp > name_lp):
                    name_lp = lp
            elif not tag.startswith(NON_CONTENT) and (content is None or lp > content[0]):
                content = (lp, tag, form)
    etym, every, heads = _constituents()
    me = word.lower()
    prod = max((len(etym[f] - {me}) for f, _ in cands if f in etym), default=0)
    prod_all = max((len(every[f] - {me}) for f, _ in cands if f in every), default=0)
    prod_head = max((len(heads[f] - {me}) for f, _ in cands if f in heads), default=0) if final else 0
    noun = [lp for tag, lp in _readings(cap(text)) if tag.startswith("NN")] if final else []
    return Element(
        text=text, lemma=lemma, final=final, link=link, n=len(text), z=round(z, 2), z_form=z_form,
        content_lp=round(content[0], 1) if content else None, content_tag=content[1] if content else "", content_form=content[2] if content else "",
        name_lp=round(name_lp, 1) if name_lp is not None else None, prod=prod, prod_all=prod_all, head_tag=_reading(cap(text))[0] if final else "",
        noun_lp=round(max(noun), 1) if noun else None, prod_head=prod_head,
    )


@dataclass
class Verdict:
    input: str
    word: str  # 대소문자를 맞춘 낱말
    status: str  # compound | single | unverified (nlp/compound.py)
    verdict: str  # ok(합성어 맞음) | bad(분해는 나왔지만 아님) | none(판정할 분해가 없음)
    reason: str  # ok | element | head | short | frequent | typo | loan | syllable | proper | prefix | suffix | unverified | unknown | simplex | derived
    is_noun: bool
    word_zipf: float
    in_lexicon: bool  # 낱말이 합성어 사전(Wiktionary)에 통째로 있는가
    route: str = ""  # 분해기가 경계를 찾은 길: lexicon(합성어 사전) | analyzer(형태 분석기) | stats(글자 통계). 분해가 없으면 ''
    parts_zipf: float = 0.0  # 요소 빈도 지수의 평균 (낱말 전체 검사 frequent 가 낱말의 빈도 지수와 견주는 값)
    elements: list[Element] = field(default_factory=list)  # 페이지가 낸 분해 (status = compound 일 때)
    attempt: list[Element] = field(default_factory=list)  # 분해하지 못했을 때, 참고로 가장 그럴듯한 경계 하나로 나눠 본 것 (판정에는 쓰지 않는다)
    analyzer: list[str] = field(default_factory=list)  # 분해기가 낸 원래 요소 (unverified 일 때 보여 준다)
    params: dict = field(default_factory=lambda: dict(DEFAULT))
    proper: bool = False  # 분석기가 낱말 전체를 이름(고유명사)으로 아는가 (3단계)
    listed: bool = False  # 합성어 사전이 이 낱말을 합성어로 적어 두었는가 (첫 구성요소가 전철인 줄은 제외, _listed_compound). 있으면 전철·접미사 파생 판정보다 사전을 따른다 (3단계)
    derivation: list[dict] = field(default_factory=list)  # 전철·접미사를 떼면 별도의 단어 한 개가 남는 경우들: [{kind: insep | sep | suffix, affix, base}] (3단계)
    near: dict | None = None  # 낱말이 말뭉치에도 합성어 사전에도 없을 때, 글자 하나만 다른 말뭉치 낱말: {"inner": {form, z, edit} | None, "tail": {form, z, edit, infl: 어미만 다른 꼴인가} | None} (5단계, verify/typo.py)
    hint: dict | None = None  # 화면에 안내할 이웃 하나: {form, z, edit, tail}. 판정이 typo 이면 걸리게 한 이웃, 아니면 빈도 지수 hint_z 이상인 이웃 (rule.near_hint)

    wikt: dict | None = None  # 사전 조회(6단계): 낱말이 독일어판 Wiktionary 표제어(또는 그 굴절형)이면 {"head": 표제어, "loan": strict | from | '', "syll": [음절 나눔 …]} (verify/wikt.py). 합성어 사전을 끈 조건에서는 None
    resplit: bool = False  # 나눈 자리가 사전의 음절 경계와 어긋나서, 음절 경계에서만 다시 나눈 분해로 바꿨는가 (6단계)
    first_split: str = ""  # 다시 나누기 전의 분해 (resplit 일 때: 'All + Eingang')

    def to_dict(self) -> dict:
        return asdict(self)


def _elements(word: str, texts: list[str], lemmas: list[str]) -> list[Element]:
    walked = boundary_walk(word, texts)
    links = walked[0] if walked else [""] * (len(texts) - 1)
    out = []
    for i, (t, l) in enumerate(zip(texts, lemmas)):
        e = features(t, l, i == len(texts) - 1, links[i] if i < len(links) else "", word)
        d = asdict(e)
        e.real, e.why = is_real(d)
        e.head_ok = head_is_noun(d)
        out.append(e)
    return out


def _attempt(word: str) -> list[Element]:
    """분해하지 못한 낱말: CharSplit 이 가장 그럴듯하다고 본 경계 하나로 나눠 본다(검증 없이). 어느 조각이 단어가 아닌지 보이는 용도."""
    try:
        cands = char_split.split_compound(word)
    except Exception:  # noqa: BLE001
        return []
    if not cands:
        return []
    _, a, b = cands[0]
    if not a or not b or (a + b).lower() != word.lower():
        return []
    a, b = word[: len(a)], cap(word[len(a):])
    return _elements(word, [a, b], [a, b])


SCAN_REASONS = ("simplex", "unknown", "unverified")  # 분해기가 나눌 자리를 못 찾은 낱말에 가를 수 있는 모든 자리를 시도해 본다 (4단계, verify/scan.py)


def _scanned(base: dict, wz: float) -> Verdict | None:
    """분해기가 못 찾은 낱말의 나눌 자리를 직접 찾는다. 조건을 모두 통과한 분해가 있으면 '합성어 맞음', 없으면 None."""
    from scan import SCAN_ROUTE, find_split  # noqa: PLC0415 — scan.py 가 이 모듈의 Element · features 를 써서 순환 import 를 피한다

    els = find_split(base["word"], wz)
    if not els:
        return None
    base = {**base, "status": "compound", "route": SCAN_ROUTE, "parts_zipf": round(sum(e.z for e in els) / len(els), 2)}
    return Verdict(**base, verdict="ok", reason="ok", elements=els)


def judge(word_in: str) -> Verdict:
    """입력한 낱말의 판정. 4단계까지의 판정(_judge)에 철자 검사(5단계)와 사전 조회(6단계)를 더한다."""
    return _lookup(_spelling(_judge(word_in)))


def _lookup(v: Verdict) -> Verdict:
    """사전 조회(6단계): 낱말이 독일어판 Wiktionary 표제어이면 어원란과 음절 나눔을 본다 (rule.lookup_reason 과 같은 순서).
    loan      어원란이 차용어라고 적었다 → bad · loan. 분해가 있든 없든 건다(고유명사 판정은 그대로 둔다 — 고유명사가 먼저다).
    syllable  '합성어 맞음'인데 나눈 자리가 음절 경계가 아니다 → 음절 경계에서만 다시 나눠 보고(scan.find_split 의 allowed, 음절 나눔이 여럿이면 차례로),
              통과하는 분해가 있으면 그것으로 바꾸고(resplit) 없으면 bad · syllable. 다시 나눈 분해도 길(route)은 그대로 둔다(철자 검사가 보는 값이라서).
    합성어 사전에 통째로 있는 낱말에는 걸지 않는다."""
    look = v.wikt
    if not look or v.in_lexicon:
        return v
    if is_loan({"wikt": look, "in_lexicon": v.in_lexicon}):
        if v.reason != "proper":
            v.verdict, v.reason = "bad", "loan"
        return v
    if v.verdict != "ok" or not DEFAULT["syllable"] or syllable_fit([asdict(e) for e in v.elements], v.word, look["syll"]):
        return v
    from scan import find_split  # noqa: PLC0415 — scan.py 가 이 모듈의 Element · features 를 써서 순환 import 를 피한다

    for variant in look["syll"]:
        pos, pts = 0, set()
        for s in variant[:-1]:
            pos += len(s)
            pts.add(pos)
        els = find_split(v.word, v.word_zipf, allowed=frozenset(pts)) if pts else None
        if els:
            v.first_split = " + ".join(e.text for e in v.elements)
            v.elements, v.resplit = els, True
            v.parts_zipf = round(sum(e.z for e in els) / len(els), 2)
            return v
    v.verdict, v.reason = "bad", "syllable"
    return v


def _lemma(form: str) -> str:
    try:
        return str(_tagger.analyze(form)[0])
    except Exception:  # noqa: BLE001 — 분석기가 못 읽는 꼴
        return ""


def _strips_back(longer: str, shorter: str) -> bool:
    """longer(= shorter + 끝 글자 하나)의 기본형이 shorter 의 앞부분인가 → 그 끝 글자는 어미다 (Stoffe → Stoff, Zwecken → Zweck).
    기본형이 긴 쪽 그대로면(Sonne → Sonne) 그 글자는 낱말의 일부라서, 짧은 쪽은 글자가 빠진 꼴이다."""
    lem = _lemma(cap(longer)).lower()
    return bool(lem) and len(lem) <= len(shorter) and shorter.lower().startswith(lem)


def _only_ending(word: str, head: str, form: str) -> bool:
    """끝 글자 이웃(form)과 입력이 어미만 다른 꼴(굴절형)인가. 낱말 전체로 보고, 분석기가 긴 낱말의 기본형을 못 잡는 때를 위해 마지막 요소(핵어)로도 본다.
    Agrarrohstoff ↔ agrarrohstoffe: 참 (Stoffe 의 기본형이 Stoff). Abendsonn ↔ abendsonne: 거짓 (Sonne 의 기본형이 Sonne)."""
    if len(form) > len(word):  # 입력 + 한 글자 = 이웃
        return _strips_back(form, word) or (bool(head) and _strips_back(head + form[-1], head))
    return _strips_back(word, form) or (len(head) > 1 and _strips_back(head, head[:-1]))  # 입력 − 끝 글자 = 이웃


def _spelling(v: Verdict) -> Verdict:
    """철자 검사(5단계): 낱말이 말뭉치에도 합성어 사전에도 없으면 글자 하나만 다른 말뭉치 낱말을 찾아 둔다(near).
    '합성어 맞음'이 될 낱말이 오타로 보이면(rule.typo_reason) 판정을 bad · typo 로 바꾼다. 분해(elements)는 그대로 실어 둔다."""
    if v.word_zipf > 0 or v.in_lexicon:
        return v
    head = v.elements[-1].text if v.elements else ""
    v.near = _summarize(_neighbors(v.word), lambda form: _only_ending(v.word, head, form))
    seen = {"word_zipf": v.word_zipf, "in_lexicon": v.in_lexicon, "route": v.route, "near": v.near}
    if v.verdict == "ok" and typo_reason(seen):
        v.verdict, v.reason = "bad", "typo"
        v.hint = near_hint(seen)
    else:
        v.hint = near_hint({**seen, "route": ""})  # 판정을 바꾸지 않는 안내 (typo 로 걸리지 않은 낱말)
    return v


def _judge(word_in: str) -> Verdict:
    word = normalize_input(word_in)
    split = split_word(word)
    wz = round(zipf(word), 2)
    base = dict(input=word_in, word=word, status=split.status, is_noun=_is_noun(word.lower()), word_zipf=wz,
                in_lexicon=lexicon.lookup_compound(word) is not None, analyzer=[u.text for u in split.analyzer_units],
                proper=_is_proper(word), derivation=_derivation(word), listed=_listed_compound(word),
                wikt=_wikt.lookup(word) if lexicon.available() else None)  # 합성어 사전을 끈 조건에서는 이 사전 조회도 하지 않는다
    derived = derived_reason(base)  # 3단계: 고유명사·파생어는 합성어 경계를 찾기 전에 '합성어 아님'

    if split.status == "compound":
        texts = [u.text for u in split.units]
        lemmas = [u.morphemes[0].lemma if u.morphemes else u.text for u in split.units]
        els = _elements(word, texts, lemmas)
        # 분해기가 경계를 찾은 길 (nlp/german.py 의 split_compound 와 같은 순서: 합성어 사전 → 형태 분석기 → 글자 통계)
        base["route"] = "lexicon" if base["in_lexicon"] else "analyzer" if _hanta_split(word) else "stats"
        base["parts_zipf"] = round(sum(e.z for e in els) / len(els), 2)
        if derived:  # 분해기가 낸 분해는 그대로 실어 둔다 (평가의 요소 단위 행렬이 같은 분해를 보도록)
            return Verdict(**base, verdict="bad", reason=derived, elements=els)
        if not all(e.real for e in els):
            return Verdict(**base, verdict="bad", reason="element", elements=els)
        if not all(e.head_ok for e in els):
            return Verdict(**base, verdict="bad", reason="head", elements=els)
        dicts = [asdict(e) for e in els]
        passed, why = whole_ok(dicts, wz, base["route"])
        if not passed:
            if why == "short":
                for e, d in zip(els, dicts):
                    e.short_weak = weak_short(d)
            return Verdict(**base, verdict="bad", reason=why, elements=els)
        return Verdict(**base, verdict="ok", reason="ok", elements=els)

    if derived:
        return Verdict(**base, verdict="bad", reason=derived)
    if split.status == "unverified":
        return _scanned(base, wz) or Verdict(**base, verdict="none", reason="unverified", attempt=_attempt(word))
    if len(split.units) == 1 and len(split.units[0].morphemes) > 1:  # 접사가 붙은 말: 합성어 경계가 없다
        return Verdict(**base, verdict="none", reason="derived")
    if wz > 0:
        return _scanned(base, wz) or Verdict(**base, verdict="none", reason="simplex")
    return _scanned(base, wz) or Verdict(**base, verdict="none", reason="unknown", attempt=_attempt(word))
