"""합성어 요소의 표면형 → 사전에서 찾아볼 후보 꼴.

판정(verdict.py, 시스템 쪽 자원)과 정답(gold.py, 독립 사전)이 **같은 형태 규칙**을 쓴다. 여기서는 사전·빈도 같은 자원을 읽지 않는다.

마지막 요소(핵어)는 온전한 낱말이어야 하므로 표면형(과 시스템 쪽에서는 분해기가 준 기본형)만 본다.
앞 요소(수식어)는 합성할 때 모양이 바뀌므로 다음도 본다.
  - 연결요소를 붙인 꼴:   Büch + er → Bücher,  Krank + en → Kranken      (surface+link)
  - 어간으로 줄어든 꼴:   Schul → Schule(+e), Schreib → schreiben(+en), Wander → wandern(+n)   (stem+…)
  - 연결요소가 요소에 붙은 채 온 꼴: Geschichts → Geschicht → Geschichte   (unlinked, unlinked+e)
"""

from __future__ import annotations

STEM_MIN = 3  # 어간 규칙은 3글자 이상에만 (de → den 같은 우연을 막는다)
LINK_ENDINGS = ("ens", "es", "en", "er", "ns", "s", "n", "e")


def candidates(text: str, lemma: str | None = None, final: bool = False, link: str = "") -> list[tuple[str, str]]:
    """[(소문자 후보 꼴, 종류)]. 앞에 있을수록 직접적인 근거다."""
    low = text.lower()
    out: list[tuple[str, str]] = [(low, "surface")]
    if lemma and lemma.lower() != low:
        out.append((lemma.lower(), "lemma"))
    if not final:
        if link:
            out.append((low + link.lower(), "surface+link"))
        if len(low) >= STEM_MIN:
            out += [(low + "e", "stem+e"), (low + "en", "stem+en"), (low + "n", "stem+n")]
        if not link:
            for end in LINK_ENDINGS:
                if low.endswith(end) and len(low) - len(end) >= STEM_MIN:
                    stem = low[: -len(end)]
                    out += [(stem, "unlinked"), (stem + "e", "unlinked+e")]
    seen: set[str] = set()
    uniq: list[tuple[str, str]] = []
    for form, kind in out:
        if form not in seen:
            seen.add(form)
            uniq.append((form, kind))
    return uniq
