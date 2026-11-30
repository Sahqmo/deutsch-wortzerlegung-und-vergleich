"""합성어 경계를 철자로 확인하는 순수 함수. 트리(tree/)와 상성 분석기(pipeline.py)가 같이 쓴다."""

from __future__ import annotations

# 연결요소. 짧은 것부터 시도한다(''가 먼저: 연결요소가 없는 경우가 가장 흔하다)
LINKS = ["", "s", "n", "e", "o", "en", "es", "er", "ns", "ens"]


def boundary_walk(word: str, parts: list[str]) -> tuple[list[str], list[tuple[int, int]]] | None:
    """합성어(word)를 요소 표면형(parts)으로 맞춰 보며 (경계마다 연결요소, 요소마다 단어 안의 [시작, 끝) 위치)를 구한다.
    표면형이 단어에서 차례로 이어지지 않으면 None (표가 어긋난 행은 버린다).
    예: ('Abfahrtszeit', ['Abfahrt', 'Zeit']) → (['s'], [(0, 7), (8, 12)])"""
    low, pos, links, spans = word.lower(), 0, [], []
    for i, part in enumerate(parts):
        part = part.lower()
        if not part or not low.startswith(part, pos):
            return None
        spans.append((pos, pos + len(part)))
        pos += len(part)
        if i == len(parts) - 1:
            break
        nxt = parts[i + 1].lower()
        for link in LINKS:
            if low.startswith(link + nxt, pos):
                links.append(link)
                pos += len(link)
                break
        else:
            return None
    return (links, spans) if pos == len(low) else None
