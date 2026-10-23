"""M2: 단어 가지치기 트리 인덱스를 만든다 → tree/tree.sqlite.

'단어 X 가 앞(head)/뒤(tail)에 오는 합성어' 를 빠르게 찾기 위한 인덱스. 재료는 둘이다.
  1) Wiktionary 합성어 표(nlp/lexicon.sqlite): 양성만 담겨 있어 정밀도가 높다. 기본 재료.
  2) 코퍼스(wordfreq) 어휘: 표에 없는 합성어를 보충한다. M1 에서 정한 필터(H&Ll)를 통과한 것만:
     HanTa 가 보통명사로 보고 기본형을 낸 말을 기존 decompose_de 에 넣어, 둘이 첫/마지막 요소에 동의할 때.
빈도는 굴절형(regenschirme)을 HanTa 기본형으로 묶어 합산한다.

표(table)
  node(key, display, zipf, noun, source)               합성어 하나(key = 소문자 기본형)
  edge(parent, side, child, part, link, via, source)   parent 가 child 의 앞(head)/뒤(tail) 요소
       part = child 에서 parent 말고 나머지 요소(트리 카드에 보이는 글자), link = 둘 사이 연결요소(-s-, -n- …)
       via  = parent 가 요소의 기본형(lemma)과 맞았는가, 표면형(surface)과만 맞았는가 (Fallschirm: 기본형 fallen, 표면형 Fall)
  meta(key, value)

실행(저장소 루트에서): nlp/.venv/Scripts/python tree/build_index.py [--limit N] [--min-zipf 1.5] [--out tree/tree.sqlite]
"""

from __future__ import annotations

import argparse
import math
import pickle
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nlp"))  # 기존 nlp 코드는 읽기 전용으로 가져다 쓴다

from wordfreq import top_n_list, word_frequency, zipf_frequency  # noqa: E402

from german import _tagger, cap, decompose_de  # noqa: E402

OUT = Path(__file__).with_name("tree.sqlite")
LEXICON = ROOT / "nlp" / "lexicon.sqlite"
# 연결요소. 짧은 것부터 시도한다(''가 먼저: 연결요소가 없는 경우가 가장 흔하다)
LINKS = ["", "s", "n", "e", "o", "en", "es", "er", "ns", "ens"]
MIN_KNOWN_ZIPF = 2.0  # 코퍼스 후보의 각 구성요소가 '아는 말'이라고 볼 최소 빈도
HANTA_ONLY_ZIPF = 3.0  # decompose_de 없이 HanTa 분해만 쓸 때 각 요소가 갖춰야 할 최소 빈도(더 엄격). 두 글자 요소(Öl)는 +1


@dataclass
class Node:
    display: str
    zipf: float
    noun: bool
    source: str


@dataclass
class Edge:
    part: str
    link: str
    via: str
    source: str


@dataclass
class Index:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: dict[tuple[str, str, str], Edge] = field(default_factory=dict)
    stats: dict[str, int] = field(default_factory=dict)

    def count(self, name: str, n: int = 1) -> None:
        self.stats[name] = self.stats.get(name, 0) + n


# ───────────── 순수 함수: 경계·분해 ─────────────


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


def boundary_links(word: str, parts: list[str]) -> list[str] | None:
    """boundary_walk 의 연결요소만. 예: ('Sonnenschirm', ['Sonne', 'Schirm']) → ['n']"""
    walked = boundary_walk(word, parts)
    return walked[0] if walked else None


def join_parts(parts: list[str], links: list[str]) -> str:
    """요소들과 경계의 연결요소를 이어 붙여 합성어 표면형을 만든다. 첫 요소만 원래 대소문자를 두고 나머지는 소문자로:
    (['Regen', 'Schirm'], ['']) → 'Regenschirm', (['Abfahrt', 'Zeit'], ['s']) → 'Abfahrtszeit'"""
    out = parts[0]
    for link, part in zip(links, parts[1:]):
        out += link + part.lower()
    return out


def binarize(parts: list[str], links: list[str], known) -> tuple[int, float]:
    """요소 n개짜리를 (앞 덩어리, 뒤 덩어리) 둘로 나누는 자리 k 를 고른다.
    양쪽 덩어리가 '아는 말'일수록 좋다(known 점수의 최솟값이 큰 쪽). 같으면 왼쪽 가지 우선(k 가 큰 쪽): (Regen+Schirm)+Ständer."""
    best_k, best = len(parts) - 1, -1.0
    for k in range(len(parts) - 1, 0, -1):
        score = min(known(join_parts(parts[:k], links[: k - 1])), known(join_parts(parts[k:], links[k:])))
        if score > best:
            best_k, best = k, score
    return best_k, best


def same_part(a: str, b: str) -> bool:
    """두 분석기가 같은 요소를 말하는가: 같거나, 한쪽이 다른 쪽에 접미사가 붙은 꼴(Sauger ~ Saug)."""
    a, b = a.lower(), b.lower()
    return min(len(a), len(b)) >= 3 and (a == b or a.startswith(b) or b.startswith(a))


def same_last(a: str, b: str) -> bool:
    """마지막 요소의 일치. same_part 에 더해, 한쪽이 다른 쪽의 끝부분이면 같은 것으로 본다
    (decompose_de 는 Teil|Nehmer 로, HanTa 는 teilnehmer 로 나누는 것처럼 쪼개는 단위가 다를 수 있다)."""
    a, b = a.lower(), b.lower()
    return same_part(a, b) or (min(len(a), len(b)) >= 3 and (a.endswith(b) or b.endswith(a)))


def zipf_from_prop(prop: float) -> float:
    """wordfreq 의 zipf 척도(10억 단어당 빈도의 log10)로 바꾼다."""
    return round(math.log10(prop) + 9, 2) if prop > 0 else 0.0


# ───────────── 분석기 보조 (캐시) ─────────────


@lru_cache(maxsize=800_000)
def hanta_lemma(word: str) -> tuple[str, str]:
    try:
        lemma, tag = _tagger.analyze(word, taglevel=1)
        return lemma, tag
    except Exception:  # noqa: BLE001
        return word, ""


DUMP = ROOT / "nlp" / "data" / "de.parquet"


@lru_cache(maxsize=1)
def wikt_nouns() -> frozenset[str]:
    """Wiktionary 덤프에 명사로 실린 낱말(대문자로 시작). 파일이 없으면 빈 집합(HanTa 태그만 쓴다)."""
    if not DUMP.exists():
        print(f"  (알림) {DUMP.name} 가 없어 Wiktionary 명사 목록 없이 HanTa 품사만 쓴다", flush=True)
        return frozenset()
    import pyarrow.parquet as pq

    rows = pq.read_table(DUMP, columns=["word", "pos"]).to_pylist()
    return frozenset(r["word"] for r in rows if "noun" in (r["pos"] or []) and r["word"][:1].isupper())


def noun_compound(last_part: str) -> bool:
    """명사 합성어로 볼 수 있는가. 합성어의 품사는 마지막 요소가 정한다.
    - 마지막 요소가 Wiktionary 에 명사로 실려 있으면 명사다. (HanTa 품사는 철자가 같은 말에서 믿을 수 없다:
      Sucht·Gänsehaut 의 Haut 는 대문자로 써도 동사(VV(FIN))로 찍힌다)
    - 실려 있지 않은 흔한 말(zipf ≥ 3)은 HanTa 가 '대문자로 쓴 꼴'을 명사(NN)로 보지 않으면(형용사·동사·부사·부정사 NNI·대명사) 아니다 (sonnenklar ← Klar).
    - 드문 말(Sauger)은 HanTa 가 모르는 말에 기본 꼬리표를 붙이므로 판단하지 않고 통과시킨다."""
    if cap(last_part) in wikt_nouns():
        return True
    tag = hanta_lemma(cap(last_part))[1]
    # 흔한 말이면 명사(NN)이거나 HanTa 가 모르는 꼬리표(NE·FM·XY)일 때만 통과: 형용사·동사·부사·부정사(NNI)·대명사(Mützenich ← Ich) 등은 아니다
    return not (zipf_frequency(last_part.lower(), "de") >= 3.0 and tag not in ("NN", "NE", "FM", "XY", ""))


def foreign(lemma: str) -> bool:
    """영어 단어로 보이는가: 영어 빈도가 3 이상이고 독일어 빈도보다 확실히 높다 (Generating). Software·Handy 같은 차용어는 독일어 쪽이 높아 통과."""
    low = lemma.lower()
    en = zipf_frequency(low, "en")
    return en >= 3.0 and en > zipf_frequency(low, "de") + 0.5


def hanta_parts(word: str) -> list[str]:
    try:
        parts = _tagger.analyze(word, taglevel=3)[1]
    except Exception:  # noqa: BLE001
        return []
    return [l for l, p in parts if not p.startswith(("FUGE", "SUF"))]


STEM_ENDINGS = ["", "e", "en", "n"]  # 어간(Farb, Sperr)을 기본형(Farbe, sperren)으로 되돌려 보는 어미


def make_known(wikt_keys: set[str]):
    """텍스트가 '아는 말'인 정도(zipf). 합성어의 앞 요소는 어간 꼴(Farb)이라서 어미를 붙인 꼴(Farbe)도 본다."""

    @lru_cache(maxsize=None)
    def known(text: str) -> float:
        low = text.lower()
        return max(max(zipf_frequency(low + e, "de"), 4.0 if low + e in wikt_keys else 0.0) for e in STEM_ENDINGS)

    return known


# ───────────── 인덱스에 간선 넣기 ─────────────


@dataclass
class Piece:
    """합성어의 한쪽 덩어리: 카드에 보일 글자(text)와 이 덩어리를 가리키는 키들((키, via))"""

    text: str
    keys: list[tuple[str, str]]


def single_piece(surface: str, lemma: str) -> Piece:
    keys = [(lemma.lower(), "lemma")]
    if surface.lower() != lemma.lower():
        keys.append((surface.lower(), "surface"))
    return Piece(surface, keys)


def add_compound(idx: Index, child_key: str, left: Piece, right: Piece, link: str, source: str) -> None:
    for key, via in left.keys:
        idx.edges.setdefault((key, "head", child_key), Edge(right.text, link, via, source))
    for key, via in right.keys:
        idx.edges.setdefault((key, "tail", child_key), Edge(left.text, link, via, source))


def add_node(idx: Index, key: str, display: str, source: str) -> None:
    if key not in idx.nodes:
        idx.nodes[key] = Node(display, 0.0, display[:1].isupper(), source)


# ───────────── 1) Wiktionary 합성어 표 ─────────────


def load_wiktionary(idx: Index):
    """표의 합성어를 간선으로 넣는다 → (표제어 키 집합, '아는 말' 점수 함수)"""
    con = sqlite3.connect(f"file:{LEXICON.as_posix()}?mode=ro", uri=True)
    rows = con.execute("select word, surfaces, lemmas, source from compound").fetchall()
    # 같은 표제어가 둘이면(대소문자만 다름) 어원 문장에서 읽은 쪽을 먼저
    rows.sort(key=lambda r: (r[3] != "etymology",))
    keys = {r[0].lower() for r in rows}
    known = make_known(keys)
    for word, surfaces, lemmas, source in rows:
        key = word.lower()
        if key in idx.nodes:
            idx.count("wiktionary_duplicate")
            continue
        parts, lems = surfaces.split("|"), lemmas.split("|")
        links = boundary_links(word, parts)
        if links is None:
            idx.count("wiktionary_skipped_misaligned")
            continue
        k = 1 if len(parts) == 2 else binarize(parts, links, known)[0]
        link = links[k - 1]
        pieces = []
        for ps, ls, ll in ((parts[:k], lems[:k], links[: k - 1]), (parts[k:], lems[k:], links[k:])):
            pieces.append(single_piece(ps[0], ls[0]) if len(ps) == 1 else Piece(join_parts(ps, ll), [(join_parts(ps, ll).lower(), "lemma")]))
        add_node(idx, key, word, "wiktionary")
        add_compound(idx, key, pieces[0], pieces[1], link, "wiktionary")
        idx.count("wiktionary_compounds")
    con.close()
    return keys, known


# ───────────── 2) 코퍼스: 굴절형 묶기 + 사전에 없는 합성어 보충 ─────────────


def aggregate_vocab(vocab: list[str], log_every: int = 100_000, cache: Path | None = None) -> dict[str, list]:
    """어휘의 각 형태를 HanTa 기본형(보통명사)으로 묶는다 → {기본형 키: [표시 기본형, 빈도 합(비율), 형태 수]}
    10분 넘게 걸려서(60만 개) 결과를 cache 파일에 저장해 두고, 같은 어휘 크기면 다시 쓴다."""
    if cache and cache.exists():
        saved = pickle.loads(cache.read_bytes())
        if saved["n"] == len(vocab):
            print(f"  저장된 기본형 묶기 결과를 쓴다: {cache.name}", flush=True)
            return saved["agg"]
    agg: dict[str, list] = {}
    for i, w in enumerate(vocab, 1):
        lemma, tag = hanta_lemma(cap(w))
        if tag == "NN" and lemma:
            entry = agg.setdefault(lemma.lower(), [lemma, 0.0, 0])
            entry[1] += word_frequency(w, "de")
            entry[2] += 1
        if i % log_every == 0:
            print(f"  기본형 묶기 {i}/{len(vocab)} ...", flush=True)
    if cache:
        cache.write_bytes(pickle.dumps({"n": len(vocab), "agg": agg}))
    return agg


@dataclass
class Verdict:
    """코퍼스 후보 하나에 대한 판정. reason 은 'ok' 또는 거절 이유 코드."""

    reason: str
    units: list[str] = field(default_factory=list)  # decompose_de 의 요소
    content: list[str] = field(default_factory=list)  # HanTa 의 요소
    links: list[str] | None = None
    spans: list[tuple[int, int]] = field(default_factory=list)  # 요소마다 합성어 안의 위치
    k: int = 1
    score: float = 0.0


def judge_candidate(key: str, lemma: str, known) -> Verdict:
    """M1 의 필터(H&Ll): HanTa·decompose_de 가 첫/마지막 요소에 동의 → 영어 단어 아님 → 명사 합성어인지(마지막 요소) → 철자로 경계 맞추기 → 구성요소가 아는 말.
    (대문자 보통명사 NN 인지는 기본형 묶기 단계에서 이미 걸렀다)"""
    units, _ = decompose_de(lemma)
    content = hanta_parts(lemma)
    parts = [u.text for u in units]
    if len(parts) < 2 and len(content) >= 2 and all(known(c) >= HANTA_ONLY_ZIPF + (1.0 if len(c) == 2 else 0.0) and len(c) >= 2 for c in content):
        # decompose_de 가 못 쪼갠 드문 합성어(Sperrbildschirm): HanTa 요소가 모두 흔한 말이면 HanTa 분해를 쓴다.
        # (Regeneration → regen + eration 같은 우연한 일치는 eration 이 흔한 말이 아니라서 걸러진다)
        parts = [cap(c) for c in content]
        agreed = True
    else:
        agreed = len(parts) >= 2 and len(content) >= 2 and same_part(parts[0], content[0]) and same_last(parts[-1], content[-1])
    if len(parts) < 2 or len(content) < 2:
        return Verdict("not_compound", parts, content)
    if foreign(lemma):
        return Verdict("foreign", parts, content)
    if not noun_compound(parts[-1]):
        return Verdict("not_noun", parts, content)
    if not agreed:
        return Verdict("disagree", parts, content)
    walked = boundary_walk(lemma, parts)
    if walked is None:
        return Verdict("misaligned", parts, content)
    links, spans = walked
    k, score = binarize(parts, links, known) if len(parts) > 2 else (1, min(known(parts[0]), known(parts[1])))
    if score < MIN_KNOWN_ZIPF:
        return Verdict("unknown_part", parts, content, links, spans, k, score)
    return Verdict("ok", parts, content, links, spans, k, score)


def add_corpus_compounds(idx: Index, agg: dict[str, list], wikt_keys: set[str], known, min_zipf: float) -> None:
    candidates = [
        (k, e) for k, e in agg.items()
        if k not in wikt_keys and len(k) >= 7 and zipf_from_prop(e[1]) >= min_zipf and e[0][:1].isupper()
    ]
    idx.count("corpus_candidates", len(candidates))
    for n, (key, (lemma, prop, _)) in enumerate(candidates, 1):
        if n % 20_000 == 0:
            print(f"  코퍼스 후보 {n}/{len(candidates)} ...", flush=True)
        v = judge_candidate(key, lemma, known)
        if v.reason != "ok":
            idx.count(f"corpus_rejected_{v.reason}")
            continue
        sides = []
        for lo, hi in ((0, v.k), (v.k, len(v.units))):
            # 카드에 보일 글자는 분석기가 준 요소 이름이 아니라 합성어 철자에서 직접 자른다 (decompose_de 가 붙이는 접두사: Ver+Teiler → 'VerTeiler')
            text = cap(lemma[v.spans[lo][0] : v.spans[hi - 1][1]])
            if hi - lo == 1:
                lem, tag = hanta_lemma(text)
                sides.append(single_piece(text, lem if tag == "NN" and lem.lower() != text.lower() and same_part(lem, text) else text))
            else:
                sides.append(Piece(text, [(text.lower(), "lemma")]))
        add_node(idx, key, lemma, "corpus")
        add_compound(idx, key, sides[0], sides[1], v.links[v.k - 1], "corpus")
        idx.count("corpus_compounds")


def explain(words: list[str]) -> None:
    """--explain: 코퍼스 후보 판정을 단계별로 보여준다 (왜 빠졌는지 확인용)."""
    con = sqlite3.connect(f"file:{LEXICON.as_posix()}?mode=ro", uri=True)
    wikt = {r[0].lower() for r in con.execute("select word from compound")}
    known = make_known(wikt)
    for w in words:
        lemma = cap(hanta_lemma(cap(w))[0]) if hanta_lemma(cap(w))[1] == "NN" else cap(w)
        v = judge_candidate(lemma.lower(), lemma, known)
        print(f"{w}: 기본형={lemma} 사전에 있음={lemma.lower() in wikt} 소문자품사={hanta_lemma(w.lower())[1]!r} 대문자품사={hanta_lemma(cap(w))[1]!r}")
        print(f"   판정={v.reason} | decompose_de={v.units} | HanTa={v.content} | 연결요소={v.links} | 이분 k={v.k} 점수={v.score:.2f}")


def assign_zipf(idx: Index, agg: dict[str, list]) -> None:
    for key, node in idx.nodes.items():
        if key in agg:
            node.zipf = zipf_from_prop(agg[key][1])
        else:
            node.zipf = round(zipf_frequency(key, "de"), 2)
            idx.count("zipf_fallback_to_headword")


# ───────────── 저장 ─────────────


def write_db(idx: Index, out: Path, meta: dict[str, str]) -> None:
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.executescript(
        """
        create table node(key text primary key, display text not null, zipf real not null, noun integer not null, source text not null);
        create table edge(parent text not null, side text not null, child text not null, part text not null,
                          link text not null, via text not null, source text not null, primary key(parent, side, child));
        create index edge_parent on edge(parent, side);
        create table meta(key text primary key, value text);
        """
    )
    con.executemany("insert into node values (?,?,?,?,?)", [(k, n.display, n.zipf, int(n.noun), n.source) for k, n in idx.nodes.items()])
    con.executemany(
        "insert into edge values (?,?,?,?,?,?,?)",
        [(p, s, c, e.part, e.link, e.via, e.source) for (p, s, c), e in idx.edges.items()],
    )
    con.executemany("insert into meta values (?,?)", list(meta.items()) + [(f"stat.{k}", str(v)) for k, v in sorted(idx.stats.items())])
    con.commit()
    con.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=600_000, help="코퍼스 어휘 크기(작게 하면 시험용으로 빠르다)")
    ap.add_argument("--min-zipf", type=float, default=1.5, help="코퍼스에서 보충할 합성어의 최소 빈도(zipf)")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--explain", nargs="+", metavar="WORT", help="인덱스를 만들지 않고 이 단어들의 코퍼스 후보 판정만 보여준다")
    args = ap.parse_args()
    if args.explain:
        explain(args.explain)
        return

    t0 = time.time()
    idx = Index()
    print("1) Wiktionary 합성어 표 읽기 ...", flush=True)
    wikt_keys, known = load_wiktionary(idx)
    print(f"   합성어 {idx.stats.get('wiktionary_compounds', 0)}개 ({time.time() - t0:.0f}s)", flush=True)

    print(f"2) 코퍼스 어휘 {args.limit}개의 굴절형 묶기 ...", flush=True)
    vocab = top_n_list("de", args.limit)
    agg = aggregate_vocab(vocab, cache=args.out.with_name(f"agg_cache_{args.limit}.pkl"))
    print(f"   보통명사 기본형 {len(agg)}개 ({time.time() - t0:.0f}s)", flush=True)

    print("3) 사전에 없는 합성어 보충 ...", flush=True)
    add_corpus_compounds(idx, agg, wikt_keys, known, args.min_zipf)
    assign_zipf(idx, agg)

    meta = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "vocab_limit": str(args.limit),
        "min_zipf": str(args.min_zipf),
        "nodes": str(len(idx.nodes)),
        "edges": str(len(idx.edges)),
    }
    write_db(idx, args.out, meta)
    print(f"\n완료: 합성어 {len(idx.nodes)}개, 간선 {len(idx.edges)}개 → {args.out} ({time.time() - t0:.0f}s)")
    for k, v in sorted(idx.stats.items()):
        print(f"   {k}: {v}")


if __name__ == "__main__":
    main()
