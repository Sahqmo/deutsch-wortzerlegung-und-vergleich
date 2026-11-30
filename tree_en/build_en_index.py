"""영어 단어 가지치기 트리 인덱스를 만든다 → tree_en/tree_en.sqlite.

재료: MorphoLex-en (Sánchez-Gutiérrez et al. 2018, https://github.com/hugomailhot/MorphoLex-en, CC BY-NC-SA 4.0).
약 6.8만 단어를 접두사 <trans< · 어근 (port) · 접미사 >ion> 로 나눈 분해(MorphoLexSegm)가 들어 있다.
어근은 원형으로 정규화돼 있다(import = <in<(port), describe = <de<(script)). 그래서 트리의 키는 철자가 아니라 이 형태소다.
이 인덱스는 원자료의 라이선스(비상업 · 출처 표기 · 동일 조건)를 이어받는다. 저장소에는 넣지 않는다(.gitignore).

독일어 트리(tree/build_index.py)와 같은 표를 쓴다.
  node(key, display, zipf, noun, source)              단어 · 형태소 · 중간 어간
  edge(parent, side, child, part, link, via, source)  parent 가 child 의 앞(head)/뒤(tail) 직접 성분
  form(form, key)                                      단어 철자(굴절형 포함) → node key
  elements(key, parts)                                 단어 → 형태소 key 들(공백 구분). 입력 단어를 요소 탭으로 나눌 때
  segm(form, segm)                                     단어 철자 → MorphoLex 분해 원문. 상성 분석기의 영어 분해(nlp/morpholex.py)가 쓴다
  meta(key, value)

키: 단어 = 소문자 단어(transport), 접두사 = trans-, 접미사 = -ion, 단어가 아닌 어근 = spect, 단어가 아닌 중간 어간 = bio+log.
직접 성분: 바깥쪽부터 한 겹씩 벗긴다. 중괄호 밖의 접미사 → 중괄호 밖의 접두사 → 어간이 여럿이면 마지막 어간 앞 → 안쪽 접미사 → 안쪽 접두사 → 마지막 어근 앞.
  transportation {<trans<(port)}>ion>  = transport + -ion,  transport = trans- + port
  unhappiness   <un<{(happy)}>ness>   = unhappy + -ness
  biology       {(bio)(log)>y>}       = bio+log + -y,      bio+log = bio + log
  rainbow       {(rain)}{(bow)}       = rain + bow

실행(저장소 루트): nlp/.venv/Scripts/python tree_en/build_en_index.py   (openpyxl 필요: pip install openpyxl)
"""

from __future__ import annotations

import math
import re
import sqlite3
import time
from pathlib import Path

import openpyxl
from wordfreq import word_frequency

HERE = Path(__file__).resolve().parent
SRC = HERE / "data" / "MorphoLEX_en.xlsx"
OUT = HERE / "tree_en.sqlite"
SOURCE = "morpholex"

TOKEN = re.compile(r"[{}]|<([a-z']+)<|\(([a-z']+)\)|>([a-z']+)>")
WORD = re.compile(r"[a-z]{2,40}")

# 형태소 하나: (종류, 글자, 중괄호 안인가, 몇 번째 중괄호 묶음인가)
Morph = tuple[str, str, bool, int]


def parse_segm(segm: str) -> list[Morph] | None:
    out: list[Morph] = []
    depth, group, pos = 0, -1, 0
    for m in TOKEN.finditer(segm):
        if segm[pos : m.start()].strip():
            return None  # 모르는 글자가 섞였다
        pos = m.end()
        t = m.group(0)
        if t == "{":
            depth += 1
            group += 1
        elif t == "}":
            depth -= 1
        elif m.group(1):
            out.append(("pre", m.group(1), depth > 0, group))
        elif m.group(2):
            out.append(("root", m.group(2), depth > 0, group))
        else:
            out.append(("suf", m.group(3), depth > 0, group))
    if segm[pos:].strip() or not out or any("'" in x[1] for x in out):
        return None
    return out


def seq_key(seq: list[Morph]) -> tuple:
    return tuple((k, t) for k, t, _, _ in seq)


def morph_key(kind: str, text: str) -> str:
    return f"{text}-" if kind == "pre" else f"-{text}" if kind == "suf" else text


def split_point(seq: list[Morph]) -> int:
    """직접 성분으로 나눌 자리 k (앞 = seq[:k], 뒤 = seq[k:])."""
    n = len(seq)
    if seq[-1][0] == "suf" and not seq[-1][2]:
        return n - 1
    if seq[0][0] == "pre" and not seq[0][2]:
        return 1
    groups = sorted({g for _, _, inside, g in seq if inside})
    if len(groups) > 1:
        return next(i for i, m in enumerate(seq) if m[2] and m[3] == groups[-1])
    if seq[-1][0] == "suf":
        return n - 1
    if seq[0][0] == "pre":
        return 1
    return n - 1


def zipf_of(freq: float) -> float:
    return round(math.log10(freq) + 9, 2) if freq > 0 else 0.0


def main() -> None:
    t0 = time.time()
    wb = openpyxl.load_workbook(SRC, read_only=True)
    forms: dict[str, list[Morph]] = {}
    raw_segm: dict[str, str] = {}  # 상성 분석기(nlp/morpholex.py)가 영어 분해에 쓴다
    for name in wb.sheetnames:
        if not re.fullmatch(r"\d-\d-\d", name):
            continue
        head = None
        for r in wb[name].iter_rows(values_only=True):
            if head is None:
                if "Word" in r and "MorphoLexSegm" in r:
                    head = (r.index("Word"), r.index("MorphoLexSegm"))
                continue
            word, segm = r[head[0]], r[head[1]]
            if not word or not segm:
                continue
            w = str(word).strip().lower()
            seq = parse_segm(str(segm).strip())
            if WORD.fullmatch(w) and seq:
                forms[w] = seq
                raw_segm[w] = str(segm).strip()
    print(f"MorphoLex 단어 {len(forms):,}개", flush=True)

    # 같은 분해를 가진 철자(alienate · alienating · alienated)는 한 단어: 가장 짧은 철자를 대표로, 빈도는 합산
    by_seq: dict[tuple, list[str]] = {}
    for w, seq in forms.items():
        by_seq.setdefault(seq_key(seq), []).append(w)
    word_of: dict[tuple, str] = {}
    freq_of: dict[str, float] = {}
    for sk, ws in by_seq.items():
        rep = min(ws, key=lambda w: (len(w), -word_frequency(w, "en"), w))
        word_of[sk] = rep
        freq_of[rep] = sum(word_frequency(w, "en") for w in ws)

    nodes: dict[str, dict] = {}
    edges: dict[tuple[str, str, str], str] = {}
    done: set[tuple] = set()

    def node_for(seq: list[Morph]) -> str:
        sk = seq_key(seq)
        if sk in word_of:
            key = word_of[sk]
            nodes.setdefault(key, {"display": key, "zipf": zipf_of(freq_of[key]), "kind": "word"})
        elif len(seq) == 1:
            key = morph_key(seq[0][0], seq[0][1])
            nodes.setdefault(key, {"display": key, "zipf": 0.0, "kind": seq[0][0]})
        else:
            key = "+".join(t for _, t, _, _ in seq)
            nodes.setdefault(key, {"display": key, "zipf": 0.0, "kind": "stem"})
        return key

    def build(seq: list[Morph]) -> str:
        key = node_for(seq)
        sk = seq_key(seq)
        if len(seq) < 2 or sk in done:
            return key
        done.add(sk)
        k = split_point(seq)
        left, right = seq[:k], seq[k:]
        lk, rk = build(left), build(right)
        edges.setdefault((lk, "head", key), "".join(t for _, t, _, _ in right))
        edges.setdefault((rk, "tail", key), "".join(t for _, t, _, _ in left))
        return key

    elements: dict[str, str] = {}
    form_key: dict[str, str] = {}
    for sk, rep in word_of.items():
        seq = forms[rep]
        build(seq)
        elements[rep] = " ".join(morph_key(k, t) for k, t, _, _ in seq)
    for w, seq in forms.items():
        form_key[w] = word_of[seq_key(seq)]

    # 단어가 아닌 노드(형태소 · 중간 어간)의 크기: 바로 위에 지은 말 중 가장 흔한 말의 빈도
    best: dict[str, float] = {}
    for (parent, _, child) in edges:
        best[parent] = max(best.get(parent, 0.0), nodes[child]["zipf"])
    for key, n in nodes.items():
        if n["kind"] != "word":
            n["zipf"] = best.get(key, 0.0)
    # 중간 어간은 아래 단계에도 단어가 아닌 노드가 있을 수 있어 한 번 더
    for (parent, _, child) in edges:
        if nodes[parent]["kind"] != "word":
            nodes[parent]["zipf"] = max(nodes[parent]["zipf"], nodes[child]["zipf"])

    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.executescript(
        """
        create table node(key text primary key, display text not null, zipf real not null, noun integer not null, source text not null, kind text not null);
        create table edge(parent text not null, side text not null, child text not null, part text not null,
                          link text not null, via text not null, source text not null, primary key(parent, side, child));
        create index edge_parent on edge(parent, side);
        create table form(form text primary key, key text not null);
        create table elements(key text primary key, parts text not null);
        create table segm(form text primary key, segm text not null);
        create table meta(key text primary key, value text);
        """
    )
    con.executemany("insert into node values (?,?,?,1,?,?)", [(k, n["display"], n["zipf"], SOURCE, n["kind"]) for k, n in nodes.items()])
    con.executemany("insert into edge values (?,?,?,?,'','lemma',?)", [(p, s, c, part, SOURCE) for (p, s, c), part in edges.items()])
    con.executemany("insert into form values (?,?)", form_key.items())
    con.executemany("insert into elements values (?,?)", elements.items())
    con.executemany("insert into segm values (?,?)", raw_segm.items())
    meta = {"built_at": time.strftime("%Y-%m-%d %H:%M:%S"), "nodes": str(len(nodes)), "edges": str(len(edges)), "source": "MorphoLex-en (CC BY-NC-SA 4.0)"}
    con.executemany("insert into meta values (?,?)", meta.items())
    con.commit()
    con.close()
    print(f"노드 {len(nodes):,} · 가지 {len(edges):,} → {OUT.name} ({time.time() - t0:.0f}초)")


if __name__ == "__main__":
    main()
