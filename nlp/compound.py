"""독일어 단어 분리 규칙 (트리 `tree/tree_lookup.split_input` 과 같은 원리): 합성어 경계에서만 나누고, 그 경계는 철자로 확인한다.

  1) 기존 분해기(decompose_de)가 요소를 2개 이상 냈으면 합성어다. 요소의 표면형을 입력 철자에 차례로 맞춰 보며(boundary_walk) 경계마다 연결요소를 구한다.
  2) 철자와 맞지 않으면(분해기가 요소를 잘못 잘랐다는 뜻) 쪼개지 않는다. 틀린 분해로 진단하는 것보다 멈추는 편이 낫다.
  3) 맞으면 요소를 합성어 단위로만 두고 접사는 떼지 않는다(Schreiber 를 schreib + -er 로 나누지 않는다). 요소의 글자는 분해기의 이름이 아니라 입력 철자에서 잘라 쓴다.
  합성어 경계가 없는 낱말(요소 1개)은 건드리지 않는다: 파생어(Gesundheit = gesund + -heit)는 접사를 그대로 떼고, 단일어(Haus)는 그대로 한 덩어리다.
"""

from __future__ import annotations

from dataclasses import dataclass

from boundary import boundary_walk
from german import decompose_de
from units import Morpheme, Unit


@dataclass
class WordSplit:
    status: str  # single(합성어 경계 없음) | compound(경계를 철자로 확인) | unverified(분해기 결과가 철자와 안 맞아 쪼개지 않음)
    units: list[Unit]  # 분석에 쓸 요소
    links: list[str]  # 연결요소(없는 경계는 뺀 것: Abfahrtszeit → ['s'])
    analyzer_units: list[Unit]  # 분해기가 낸 원래 요소 (독일어 단어로 볼 만한지 판단하는 데 쓴다)


def split_word(word: str) -> WordSplit:
    """word 는 대소문자를 명사 철자에 맞춘 것(pipeline.normalize_input)."""
    units, _ = decompose_de(word)
    if len(units) < 2:
        return WordSplit("single", units, [], units)

    walked = boundary_walk(word, [u.text for u in units])
    if walked is None:
        whole = Unit(word, [Morpheme(word, word, role="root", origin="native", lang="de")])
        return WordSplit("unverified", [whole], [], units)

    links, spans = walked
    out: list[Unit] = []
    for u, (a, b) in zip(units, spans):
        text = u.text[:1] + word[a + 1 : b]  # 첫 글자의 대소문자만 분해기를 따르고 나머지는 입력 철자
        # 기본형은 분해기가 어근 하나로 본 요소에서만 그대로 쓴다(Kranke → krank). 접사가 붙은 요소는 요소 그대로가 기본형이다.
        lemma = u.morphemes[0].lemma if len(u.morphemes) == 1 else text
        out.append(Unit(text, [Morpheme(text, lemma, role="root", origin="native", lang="de")]))
    return WordSplit("compound", out, [link for link in links if link], units)
