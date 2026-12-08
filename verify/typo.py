"""철자 검사(5단계)의 특징: 말뭉치에 없는 낱말에서 글자 하나만 고치면 말뭉치에 있는 낱말이 되는가 (오타로 보이는 입력).

사용자가 정한 기준(2026-12-08): '사전에 존재하지 않는 대신 가장 가까운 존재하는 단어가 있다'.
  · 존재하는가 = wordfreq 말뭉치 빈도 목록에 있는가. 낱말 자체가 목록에 있거나(빈도 지수 > 0) 합성어 사전에 통째로 있으면 이 검사를 하지 않는다(verdict.py).
  · 가까운가 = 편집거리 1: 글자 하나 바꾸기(sub) · 빼기(del) · 넣기(ins) · 이웃한 두 글자 자리 바꾸기(swap).
  · 끝 글자를 빼거나 끝에 한 글자를 붙여서 닿는 이웃(tail)은 따로 센다. 복수·격 어미 꼴이 이렇게 닿아서
    (Agrarrohstoff → agrarrohstoffe) 글자 수만으로는 오타와 가를 수 없다. 그 꼴이 어미만 다른 꼴(굴절형)인지는
    형태 분석기가 있어야 알 수 있어서 부르는 쪽(verdict._only_ending)이 판단해 넘겨준다(summarize 의 is_ending).
    굴절형이 아닌 끝 글자 이웃(Abendsonn → abendsonne)만 오타의 근거가 된다(rule.typo_neighbor).

여기서는 이웃을 찾기만 한다(가장 흔한 이웃 하나씩). 어느 빈도부터 오타로 볼지는 규칙의 몫이다(rule.typo_reason 의 typo_z).

**시스템 쪽 자원만 쓴다**: wordfreq 빈도 목록. 정답을 만드는 독립 사전(Hunspell · Wiktionary 표제어 …, gold.py)도, 합성어 사전(Wiktionary 어원)도 읽지 않는다.
(합성어 사전은 평가의 정답과 같은 Wiktionary 에서 왔고, 평가용 없는 말은 그 사전의 합성어에서 글자 하나를 바꿔 만들었다. 거기서 이웃을 찾으면 평가가 순환한다.)
"""

from __future__ import annotations

from functools import lru_cache

from wordfreq import get_frequency_dict, zipf_frequency

ALPHABET = "abcdefghijklmnopqrstuvwxyzäöüß"


@lru_cache(maxsize=1)
def _vocab() -> dict:
    return get_frequency_dict("de")  # 63만여 꼴. 키는 소문자이고 ß 는 ss 로 접혀 있다 (wordfreq 가 casefold 한다)


def _key(form: str) -> str:
    return form.replace("ß", "ss")


def _edits(w: str):
    """편집거리 1의 꼴들 → (꼴, 편집 종류)."""
    n = len(w)
    for i in range(n):
        yield w[:i] + w[i + 1:], "del"
    for i in range(n - 1):
        if w[i] != w[i + 1]:
            yield w[:i] + w[i + 1] + w[i] + w[i + 2:], "swap"
    for i in range(n):
        for c in ALPHABET:
            if c != w[i]:
                yield w[:i] + c + w[i + 1:], "sub"
    for i in range(n + 1):
        for c in ALPHABET:
            yield w[:i] + c + w[i:], "ins"


def neighbors(word: str) -> list[dict]:
    """글자 하나만 다른 말뭉치 낱말 모두 → [{form, z, edit, where}], 흔한 순.
    where: tail = 끝 글자를 빼거나 끝에 한 글자를 붙인 꼴 (Hauss → Haus, Stoff → Stoffe: 같은 글자를 겹쳐 쓴 것도 여기에 든다),
           last = 끝 글자만 바꾼 꼴 (Stoffe → Stoffs), inner = 그 밖 (낱말 안쪽의 편집)."""
    w = word.lower()
    if len(w) < 2:
        return []
    vocab, me = _vocab(), _key(w)
    tails = {_key(w[:-1])} | {_key(w + c) for c in ALPHABET}
    lasts = {_key(w[:-1] + c) for c in ALPHABET}
    found: dict[str, dict] = {}
    for form, edit in _edits(w):
        key = _key(form)
        if key == me or key in found or key not in vocab:
            continue
        z = round(zipf_frequency(form, "de"), 2)
        if z > 0:
            found[key] = {"form": form, "z": z, "edit": edit, "where": "tail" if key in tails else "last" if key in lasts else "inner"}
    return sorted(found.values(), key=lambda x: -x["z"])


def summarize(nbs: list[dict], is_ending) -> dict | None:  # noqa: ANN001
    """이웃 목록(neighbors 의 결과) → {"inner": {form, z, edit} | None, "tail": {form, z, edit, infl} | None}, 하나도 없으면 None.
    inner = 낱말 안쪽의 편집(끝 글자만 바꾼 것도 여기에 넣는다)으로 닿는 가장 흔한 이웃.
    tail  = 끝 글자를 빼거나 끝에 한 글자를 붙여 닿는 이웃. is_ending(이웃 꼴) 이 참이면 어미만 다른 꼴(굴절형)이다(infl = True).
            굴절형이 아닌 이웃이 있으면 그중 가장 흔한 것을, 없으면 가장 흔한 굴절형 이웃을 싣는다."""
    pick = lambda nb: {k: nb[k] for k in ("form", "z", "edit")}  # noqa: E731
    inner = next((pick(nb) for nb in nbs if nb["where"] != "tail"), None)  # 흔한 순이라 처음 만난 것이 가장 흔하다
    tail = None
    for nb in nbs:
        if nb["where"] != "tail":
            continue
        if not is_ending(nb["form"]):
            tail = {**pick(nb), "infl": False}
            break
        tail = tail or {**pick(nb), "infl": True}
    return {"inner": inner, "tail": tail} if inner or tail else None
