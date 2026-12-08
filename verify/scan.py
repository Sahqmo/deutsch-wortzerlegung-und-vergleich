"""나눌 자리 찾기(4단계): 분해기가 경계를 못 찾은 낱말을 직접 가르는 모든 자리에서 시도해 본다.

기존 분해기(nlp/compound.split_word)는 합성어 사전 → 형태 분석기 → 글자 통계(CharSplit)의 순서로 경계를 찾고, 셋 다 못 찾으면 '분해 없음'이다
(판정 단계에서 막히는 합성어는 11%뿐이고, 놓친 합성어의 89%는 이 단계에서 나눌 자리를 못 찾은 것이었다 — verify/결과.md).

여기서는 낱말을 둘(또는 셋)로 가르는 모든 자리와 연결요소(-s- · -n- · -en- …)를 시도해서,
**조각이 모두 실제 단어이고(rule.is_real) 마지막 조각이 명사이며(rule.head_is_noun) 짧은 조각 검사(rule.whole_ok)도 통과하는 분해**가 있으면 합성어로 본다.
후보가 여럿이면 조각 빈도 지수의 평균(Koehn & Knight 2003 의 기하평균)이 가장 높은 것, 같으면 조각이 적은 것, 그래도 같으면 연결요소를 덜 쓴 것을 고른다.

설정값(SCAN_DEFAULT)은 dev 낱말에서만 골랐다 (verify/결과.md 16절): 3조각까지, 조각은 4글자 이상이거나 3글자이면서 다른 합성어 10개 이상에 쓰인 것.
(처음에는 4글자 이상만 썼다. 짧은 조각을 무조건 허용하면 늘어난 통과의 정밀도가 62% 였고, 쓰임이 10개 이상인 것만 허용하면 77% 였다. dev 에서 MCC 0.789 → 0.800.)
적용 범위도 dev 에서 정했다: 분해기가 '단순어'(simplex)·'미확인'(unverified)·'말뭉치에 없음'(unknown)으로 본 낱말만. '파생어'(derived)로 본 낱말은 맞힌 것 4개에 거짓 통과 11개라서 뺐다.

판정과 같은 시스템 쪽 자원만 쓴다(형태 분석기 · 합성어 사전의 구성요소 · wordfreq). 정답을 만드는 독립 사전은 읽지 않는다(gold.py 를 가져오지 않는다).
판정 규칙(rule.py)은 그대로이고, 여기서는 후보를 만들어 그 규칙으로 걸러 낼 뿐이다.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from functools import lru_cache

from boundary import LINKS
from german import cap
from rule import DEFAULT, EVIDENCE, HEAD_EVIDENCE, whole_ok
from verdict import Element, features, head_is_noun, is_real

SCAN_DEFAULT = {
    "min_piece": 3,  # 조각의 최소 글자 수 (연결요소 제외). 3글자 조각은 아래 short_prod 를 통과해야 한다
    "max_parts": 3,  # 조각의 최대 개수
    "max_len": 28,  # 이보다 긴 낱말은 시도하지 않는다 (시간)
    "short_len": 3,  # 이 글자 수 이하인 조각을 '짧은 조각'으로 본다 (min_piece 가 이보다 클 때는 쓰이지 않는다)
    "short_prod": 10,  # 짧은 조각이 다른 합성어 몇 개 이상에서 구성요소로 쓰였어야 하는가 (Eis · Rad · Tee 는 통과, Pro · Ute · Ken 은 걸린다)
    "use": EVIDENCE,  # 조각을 실제 단어로 보는 근거 (rule.is_real 의 use)
    "head_use": HEAD_EVIDENCE,  # 마지막 조각을 명사로 보는 근거 (rule.head_is_noun 의 head_use)
}
SCAN_ROUTE = "scan"


@lru_cache(maxsize=300_000)
def _piece(text: str, final: bool, link: str, word: str) -> Element:
    return features(text, text, final, link, word)  # 근거(real · why · head_ok)는 부르는 쪽이 설정에 맞춰 매긴다


def _segmentations(word: str, start: int, parts_left: int, min_piece: int, use: tuple[str, ...], allowed: frozenset[int] | None = None):
    """word[start:] 을 가르는 [(조각, 이 조각 뒤의 연결요소)] 목록들. 마지막 조각의 연결요소는 ''.
    allowed 가 있으면 그 자리(연결요소까지 지난 글자 위치)에서만 가른다 — 사전의 음절 경계에서만 나누게 할 때 쓴다(6단계)."""
    low, n = word.lower(), len(word)
    if n - start >= min_piece:
        yield [(cap(word[start:]), "")]
    if parts_left <= 1:
        return
    for i in range(start + min_piece, n - min_piece + 1):
        for link in LINKS:
            j = i + len(link)
            if low[i:j] == link and n - j >= min_piece and (allowed is None or j in allowed):
                first = word[start:i]
                if not is_real(asdict(_piece(first, False, link, word)), use)[0]:  # 앞 조각이 단어가 아니면 더 가르지 않는다
                    continue
                for rest in _segmentations(word, j, parts_left - 1, min_piece, use, allowed):
                    yield [(first, link)] + rest


def find_split(word: str, word_zipf: float, allowed: frozenset[int] | None = None, **params: object) -> list[Element] | None:
    """분해기가 못 찾은 낱말의 나눌 자리. 조건을 모두 통과한 분해 가운데 가장 그럴듯한 것, 없으면 None.
    allowed: 가를 수 있는 자리를 이것으로 한정한다(사전의 음절 경계, 6단계). None 이면 모든 자리."""
    p = {**SCAN_DEFAULT, **{k: v for k, v in params.items() if k in SCAN_DEFAULT}}
    rule_params = {k: v for k, v in params.items() if k in DEFAULT}
    if len(word) > p["max_len"]:
        return None
    best: tuple[float, int, list[Element]] | None = None
    for seg in _segmentations(word, 0, p["max_parts"], p["min_piece"], p["use"], allowed):
        if len(seg) < 2:
            continue
        els = [replace(_piece(t, i == len(seg) - 1, link, word)) for i, (t, link) in enumerate(seg)]
        ok = True
        for e in els:
            d = asdict(e)
            e.real, e.why = is_real(d, p["use"])
            e.head_ok = head_is_noun(d, p["head_use"])
            ok = ok and e.real and e.head_ok
        if not ok or any(e.n <= p["short_len"] and e.prod < p["short_prod"] for e in els):
            continue
        if not whole_ok([asdict(e) for e in els], word_zipf, SCAN_ROUTE, **rule_params)[0]:
            continue
        score = sum(e.z for e in els) / len(els)
        n_links = sum(1 for _, link in seg if link)  # 점수와 조각 수가 같으면 연결요소를 덜 쓴 쪽 (Unter + See + Kabel 이 Unt + er + See + Kabel 보다 먼저)
        key = (round(score, 6), -len(els), -n_links)
        if best is None or key > best[0]:
            best = (key, els)
    return best[1] if best else None
