"""판정 규칙 (자원을 읽지 않는 순수 함수). 화면의 판정(verdict.py)과 평가(run_eval.py)가 같은 규칙을 쓴다.

요소 하나를 실제 단어로 보는 근거 — 하나라도 있으면 된다 (is_real):
  analyzer   형태 분석기(HanTa)가 그 꼴을 내용어(명사·동사·형용사 …)로 안다. 모르는 말에 붙이는 추측 품사와는 로그확률로 구별된다.
  compounds  다른 합성어 여러 개에서 구성요소로 쓰였다 (Wiktionary 어원란에 사람이 적은 구성요소).
  name       분석기가 이름(고유명사)으로 알고, 말뭉치 빈도가 충분하다 (Goethe|zeit, Holland|rad).
  corpus     긴 요소인데 말뭉치에 실제로 나온다 (분석기가 모르는 파생 명사: Verhüttung, Waschung). 짧은 조각은 우연히도 나오므로 길이를 건다.

그리고 마지막 요소(핵어)는 명사여야 한다 (head_is_noun) — 하나라도 있으면 된다:
  top        대문자로 썼을 때 분석기의 첫 품사가 명사(NN…)나 이름(NE)이다.
  reading    첫 품사는 아니어도 분석기가 아는 명사 읽기가 있다 (Spitz, Breite, Rund).
  compounds  다른 합성명사의 마지막 요소로 사전에 적혀 있다 (Wal, Rahm, Heck — 분석기가 명사로 모르는 것).

요소가 모두 통과해도, 낱말 전체가 합성어로 읽히는지를 한 번 더 본다 (whole_ok) — 2단계, 2026-12-06:
  분해기가 경계를 찾는 길은 셋이다. 합성어 사전에 낱말이 통째로 있다(lexicon), 형태 분석기가 스스로 둘 이상으로 읽는다(analyzer),
  둘 다 아니어서 글자 통계(CharSplit)로 가장 그럴듯한 자리를 찾았다(stats). 합성어가 아닌 낱말을 쪼갠 것은 거의 다 마지막 길에서 나온다
  (Programm → Pro + Gramm, Minute → Min + Ute). 그래서 마지막 길로 나온 분해에만 두 가지를 더 본다. 하나라도 걸리면 합성어로 보지 않는다.
  short      3글자 이하인 요소는 다른 합성어 하나 이상에서 구성요소로 쓰인 적이 있어야 한다 (Tee · Rad · Eis 는 통과, Pro · Ute · Ken 은 걸린다).
  frequent   (꺼 둠: kk = None) 낱말이 요소들보다 더 흔하면 요소를 이어 만든 말이 아니라 원래 한 낱말로 본다: 낱말의 빈도 지수 ≥ 요소 빈도 지수의 평균.
             (로그 빈도의 평균 = 빈도의 기하평균. Koehn & Knight 2003 의 합성어 분해 기준과 같다.) 말뭉치에 없는 낱말에는 적용하지 않는다.
             꺼 둔 까닭: 흔한 실제 합성어는 거의 다 낱말이 조각보다 흔해서, Rucksack · Staubsauger · Frankreich 를 막고 Schokolade 와 구별하지 못한다.
             처음엔 dev 에서 골라 켰지만(dev 의 실제 합성어는 드문 낱말이 많아 하나도 안 막혔다), 사용자 지적으로 test 에서 막힌 낱말을 보고 껐다 (verify/결과.md 4절).

3단계, 2026-12-07 — 낱말 전체가 파생어나 고유명사이면 합성어 경계를 찾기 전에 '합성어 아님'으로 판정한다 (사용자가 정한 기준, derived_reason):
  proper   고유명사. 분석기가 낱말 전체를 이름(NE)으로 안다 (Frankreich · Goethe · Berlin). 일단 모두 '합성어 아님'이다.
  prefix   분리·비분리 전철(ab · ver …)로 시작하고, 그 뒤가 별도의 단어 '한 개'로 존재한다 (Abfahrt = ab + Fahrt, Verkehr = ver + kehr(en)).
  suffix   접미사(-ung · -heit …)로 끝나고, 그 앞이 별도의 단어 '한 개'로 존재한다 (Freiheit = frei + heit, Abtreibung = abtreib(en) + ung).
  '별도의 단어 한 개'란 분석기가 아는 내용어이고(로그확률 LP_KNOWN 이상) 분석기가 스스로 둘 이상으로 쪼개지 않는 꼴이다. 그래서
  Schulbildung 은 -ung 앞의 Schulbild 가 둘로 쪼개져 파생어가 아니고(→ 합성어 검사로), Abfahrtszeit 도 ab 뒤의 fahrtszeit 가 한 단어가 아니라서 합성어 검사로 간다.
  동사는 어간 꼴(abtreib · kehr)로 나오므로 + en · + n 도 같이 찾는다. 이 판정은 낱말마다 분석기의 읽기를 모으는 일이라 verdict.py 가 하고(derivation, proper),
  여기서는 모아 온 것을 읽기만 한다. 전철·접미사 목록은 아래 PREFIXES · SUFFIXES 이고 dev 낱말에서 걸린 낱말의 부류를 본 뒤에도 늘리거나 줄이지 않았다.

5단계, 2026-12-08 — 철자 검사 (사용자가 정한 기준: '사전에 존재하지 않는 대신 가장 가까운 존재하는 단어가 있다', typo_reason):
  typo     위의 검사를 모두 통과해 '합성어 맞음'이 될 낱말인데, 낱말 자체는 말뭉치에 없고(빈도 지수 0) 합성어 사전에도 없으며,
           글자 하나만 고치면(바꾸기 · 빼기 · 넣기 · 이웃한 두 글자 자리 바꾸기) 말뭉치에 있는 낱말이 된다 → 오타로 보고 '합성어 맞음'을 주지 않는다.
           끝 글자를 빼거나 끝에 한 글자를 붙여 닿는 이웃은 어미만 다른 꼴(굴절형)이 아닐 때만 센다(typo_tail). 복수·격 어미 꼴은 오타가 아니다:
           Agrarrohstoff ↔ agrarrohstoffe 는 굴절형이라 세지 않고, Abendsonn ↔ abendsonne 는 'Sonne' 의 e 가 어미가 아니라서 센다.
           굴절형인지는 형태 분석기로 본다(verdict._only_ending: 긴 쪽의 기본형이 짧은 쪽으로 돌아오는가 — 낱말 전체 또는 마지막 요소).
           나눌 자리 찾기(scan)로 나온 분해에만 건다. 형태 분석기나 글자 통계가 스스로 나눈 낱말에서는 걸리는 것이 거의 다 실제 합성어였다
           (dev: Kuchenmesser ↔ küchenmesser, Brandschatz ↔ brandschutz). 없는 말이 '합성어 맞음'을 받는 길도 거의 다 나눌 자리 찾기다(dev 64개 중 63개).
  이웃을 찾는 일은 verify/typo.py 가 하고(wordfreq 만 읽는다), 여기서는 찾아 온 이웃(v["near"])의 빈도 지수를 문턱(typo_z)과 견주기만 한다.
  문턱(typo_z)과 적용할 길(typo_routes)은 dev 에서 정했다 (select_typo.py, verify/결과.md 17절). 문턱 1.0 은 '말뭉치 목록에 있는 낱말이면 모두'라는 뜻이다(목록의 최저가 1.0).
  판정을 바꾸지 않는 안내(near_hint): 낱말이 말뭉치에 없고 빈도 지수 hint_z 이상인 이웃이 있으면(굴절형인 끝 글자 이웃은 빼고, 길과 무관) 화면이 그 낱말을 알려 준다.

6단계, 2026-12-08 — 사전 조회 (사용자 지적: 'Schokolade · Zinnober 는 합성어가 아닌데 맞다고 한다', lookup_reason):
  지금까지의 검사는 '조각이 실제 단어인가'만 본다. 그래서 다른 언어에서 통째로 들어온 낱말이 우연히 단어 둘로 갈리면 통과했다. 사전은 그 낱말이 어디서 왔고
  어디서 끊어 읽는지를 적어 두었다. 낱말이 독일어판 Wiktionary 의 표제어(또는 그 격 · 수 굴절형)이면 두 가지를 더 본다 (verify/wikt.py 가 찾아 온 v["wikt"]):
  loan      어원란이 차용어라고 적었다 → '합성어 아님'(외래어). 사용자가 정한 기준: 외래어는 합성어보다 먼저 외래어로 본다.
            좁게(strict) = 'entlehnt · Entlehnung · Lehnwort · Fremdwort' 라고 직접 적은 것 (Schokolade · Transport · Generation).
            넓게(broad) = 거기에 '다른 언어에서 왔다'고만 적은 것까지 (Zinnober: persisch … > lateinisch cinnābari > mittelhochdeutsch zinober).
            번역 차용(Lehnübersetzung: Wolkenkratzer)이나 합성(Kompositum · zusammengesetzt)을 말하는 어원란은 차용어로 보지 않는다.
            분해가 있든 없든 건다(판정 없음 → 합성어 아님 · 외래어). '합성어 맞음'을 막는 것은 분해가 통과하던 낱말뿐이다.
  syllable  나눈 자리가 사전의 음절 경계(Worttrennung)가 아니다 → 그 분해는 합성어의 경계가 아니다 (Zin·no·ber 를 Zinn + Ober 로, Ge·ne·ra·ti·on 을 Gen + Ration 으로).
            독일어 맞춤법에서 합성어는 구성요소의 경계에서 끊어 읽으므로(Staub·sau·ger, Re·gen·schirm), 합성어의 경계는 언제나 음절 경계다.
            어긋나면 verdict.py 가 음절 경계에서만 다시 나눠 보고(scan.find_split 의 allowed), 거기서도 통과하는 분해가 없을 때 '합성어 아님'이 된다
            (Alleingang: All + Eingang 은 어긋나지만 Al·lein·gang 의 경계에서 Allein + Gang 이 통과한다).
  합성어 사전에 통째로 있는 낱말(in_lexicon)에는 둘 다 걸지 않는다 — 사전이 합성어로 적어 둔 낱말은 사전을 따른다(3단계의 lexicon_wins 와 같은 원칙).
  어느 표지를 쓸지는 dev 에서 정했다 (select_lookup.py, verify/결과.md 18절). 평가의 정답을 만드는 데 쓴 칸(morph_type · 표제어 목록)은 읽지 않는다.

요소는 dict 로 받는다(verdict.Element 를 asdict 한 것, 또는 예측 덤프의 요소):
  n, z, content_lp, name_lp, prod, prod_all, final, head_tag, noun_lp, prod_head

문턱값(DEFAULT)은 dev 자료에서만 정했다. 요소 검사는 run_eval.py dev, 낱말 전체 검사는 select_whole.py (verify/결과.md 9절).
"""

from __future__ import annotations

LP_KNOWN = -25.0  # HanTa 의 낱말 품사 로그확률. 아는 낱말은 -8 ~ -22, 모르는 낱말의 추측은 -30 아래로 갈린다
DEFAULT = {
    "k_prod": 1,  # 다른 합성어 몇 개 이상에서 구성요소로 쓰였으면 실제 단어로 보는가
    "prod_key": "prod",  # prod = 어원 분석만 | prod_all = 파생어 목록에서 온 줄까지
    "len_prod": 3,  # 합성어 근거를 인정하는 요소의 최소 글자 수
    "z_name": 3.0,  # 이름(NE)으로 아는 낱말에 요구하는 빈도 지수
    "len_corpus": 7,  # 말뭉치 근거를 인정하는 요소의 최소 글자 수 (0 = 이 근거를 쓰지 않는다)
    "z_corpus": 2.0,  # 그때 요구하는 빈도 지수
    "k_head": 1,  # 다른 합성명사 몇 개 이상의 마지막 요소였으면 명사로 보는가
    # ── 낱말 전체 검사 (글자 통계로 경계를 찾은 분해에만) ──
    "len_short": 3,  # 이 글자 수 이하인 요소를 '짧은 요소'로 본다
    "k_short": 1,  # 짧은 요소는 다른 합성어 몇 개 이상에서 구성요소로 쓰였어야 하는가 (0 = 이 검사를 하지 않는다)
    "kk": None,  # 낱말의 빈도 지수 − 요소 빈도 지수의 평균이 이 값 이상이면 한 낱말로 본다 (None = 이 검사를 하지 않는다. 지금은 꺼 둔다: 0.0 이 이전 규칙)
    # ── 낱말 전체가 파생어·고유명사인가 (3단계) ──
    "proper": True,  # 고유명사는 '합성어 아님'
    "prefix": ["insep", "sep"],  # 전철 파생으로 볼 전철의 종류 (비어 있으면 이 검사를 하지 않는다)
    "suffix": True,  # 접미사 파생을 '합성어 아님'으로 볼 것인가
    "lexicon_wins": True,  # 합성어 사전(Wiktionary 어원)이 합성어로 적어 둔 낱말(첫 구성요소가 전철인 줄은 제외)은 전철·접미사 파생 판정보다 사전을 따른다. 고유명사에는 적용하지 않는다
    # ── 철자 검사 (5단계): 말뭉치에 없는 낱말인데 글자 하나만 다른 낱말이 말뭉치에 있는가 ──
    "typo_z": 1.0,  # 그 이웃 낱말의 빈도 지수가 이 값 이상이면 오타로 본다 (None = 이 검사를 하지 않는다. 1.0 = 말뭉치 목록에 있는 낱말이면 모두)
    "typo_routes": ["scan"],  # 어느 길로 나온 분해에 적용하는가 (합성어 사전에 통째로 있는 낱말은 길과 무관하게 적용하지 않는다)
    "typo_tail": True,  # 끝 글자 이웃도, 어미만 다른 꼴(굴절형)이 아니면 오타로 본다 (Abendsonn ↔ abendsonne). False = 끝 글자 이웃은 세지 않는다
    "hint_z": 2.0,  # 판정을 바꾸지 않고 화면에 안내만 하는 이웃의 빈도 지수 문턱 (굴절형인 끝 글자 이웃은 안내하지 않는다. None = 안내하지 않는다)
    # ── 사전 조회 (6단계): 독일어판 Wiktionary 의 어원란과 음절 나눔 (표제어인 낱말에만, 합성어 사전에 통째로 있는 낱말은 빼고) ──
    "loan": "strict",  # 어원란이 차용어라고 적은 낱말은 '합성어 아님': "strict"(빌려 왔다고 직접 적은 것만) | "broad"(다른 언어에서 왔다고만 적은 것까지) | None(이 검사를 하지 않는다). dev 에서 strict 로 정했다(broad 는 Fernsehen · Himmelskönigin 을 막았다)
    "syllable": True,  # 나눈 자리가 사전의 음절 경계가 아닌 분해는 합성어의 경계로 보지 않는다 (False = 이 검사를 하지 않는다)
}
# 전철·접미사 목록 (소문자). 판정을 만들 때 정한 것이고, 평가에서 걸린 낱말을 보고 고르지 않았다.
PREFIXES = {
    "insep": ("be", "ge", "er", "ver", "zer", "ent", "emp", "miss"),  # 비분리 전철
    "sep": ("ab", "an", "auf", "aus", "bei", "ein", "mit", "nach", "vor", "zu", "durch", "über", "um", "unter", "wider", "wieder", "hinter",
            "weg", "her", "hin", "fort", "los", "zurück", "zusammen", "heraus", "herein", "hinaus", "hinein", "heran", "herab", "hinab",
            "herauf", "hinauf", "herum", "voran", "vorbei", "entgegen", "nieder", "weiter", "empor"),  # 분리 전철
}
SUFFIXES = ("ung", "heit", "keit", "schaft", "tum", "nis", "ling", "chen", "lein", "in", "ei", "er", "ismus", "ist", "ität")
MIN_BASE = 3  # 전철·접미사를 떼고 남은 꼴의 최소 글자 수
EVIDENCE = ("analyzer", "compounds", "name", "corpus")
HEAD_EVIDENCE = ("top", "reading", "compounds")
ROUTES = ("lexicon", "analyzer", "stats", "scan")  # 분해기가 경계를 찾은 길 (scan: 분해기가 못 찾아서 verify/scan.py 가 가를 수 있는 모든 자리에서 찾은 것, 4단계)


def is_real(e: dict, use: tuple[str, ...] = EVIDENCE, **params: object) -> tuple[bool, str]:
    """요소가 실제 단어인가, 그리고 그 근거. use: 쓸 근거(하나씩 빼 보는 실험용). params: DEFAULT 를 덮어쓸 값."""
    p = {**DEFAULT, **params}
    if "analyzer" in use and e["content_lp"] is not None and e["content_lp"] >= LP_KNOWN:
        return True, "analyzer"
    if "compounds" in use and e["n"] >= p["len_prod"] and e[p["prod_key"]] >= p["k_prod"]:
        return True, "compounds"
    if "name" in use and e["name_lp"] is not None and e["name_lp"] >= LP_KNOWN and e["z"] >= p["z_name"]:
        return True, "name"
    if "corpus" in use and p["len_corpus"] and e["n"] >= p["len_corpus"] and e["z"] >= p["z_corpus"]:
        return True, "corpus"
    return False, ""


def head_is_noun(e: dict, head_use: tuple[str, ...] = HEAD_EVIDENCE, **params: object) -> bool:
    """핵어가 명사인가. 핵어가 아닌 요소는 언제나 True. (Wie|der 의 der, Geh|alt 의 alt 를 거른다)"""
    if not e["final"]:
        return True
    p = {**DEFAULT, **params}
    if "top" in head_use and e["head_tag"].startswith(("NN", "NE")):
        return True
    if "reading" in head_use and e["noun_lp"] is not None and e["noun_lp"] >= LP_KNOWN:
        return True
    return "compounds" in head_use and e["prod_head"] >= p["k_head"]


def split_ok(elements: list[dict], use: tuple[str, ...] = EVIDENCE, head_use: tuple[str, ...] | None = HEAD_EVIDENCE, **params: object) -> bool:
    """분해 하나가 적절한가: 요소가 모두 실제 단어이고 핵어가 명사. head_use = None 이면 핵어 검사를 하지 않는다."""
    return bool(elements) and all(is_real(e, use, **params)[0] and (head_use is None or head_is_noun(e, head_use, **params)) for e in elements)


def weak_short(e: dict, **params: object) -> bool:
    """짧은데 다른 합성어에서 구성요소로 쓰인 적이 거의 없는 요소인가 (우연히 단어처럼 보이는 조각)."""
    p = {**DEFAULT, **params}
    return bool(p["k_short"]) and e["n"] <= p["len_short"] and e["prod"] < p["k_short"]


def whole_ok(elements: list[dict], word_zipf: float, route: str, **params: object) -> tuple[bool, str]:
    """요소 검사를 통과한 분해를 낱말 전체로 한 번 더 본다 → (통과했는가, 걸린 까닭 short | frequent | '').
    route: 분해기가 경계를 찾은 길. 합성어 사전(lexicon)이나 형태 분석기(analyzer)가 낸 분해는 그대로 믿고, 글자 통계(stats)나 가를 수 있는 모든 자리를 시도해 찾은 것(scan)만 본다."""
    p = {**DEFAULT, **params}
    if route not in ("stats", "scan") or not elements:
        return True, ""
    if any(weak_short(e, **p) for e in elements):
        return False, "short"
    if p["kk"] is not None and word_zipf > 0 and word_zipf - sum(e["z"] for e in elements) / len(elements) >= p["kk"]:
        return False, "frequent"
    return True, ""


def word_ok(elements: list[dict], word_zipf: float, route: str, **params: object) -> bool:
    """분해 하나에 대한 '합성어 맞음': 요소가 모두 실제 단어이고 핵어가 명사이며(split_ok), 낱말 전체 검사도 통과한다(whole_ok)."""
    return split_ok(elements, **params) and whole_ok(elements, word_zipf, route, **params)[0]


def derived_reason(v: dict, **params: object) -> str:
    """낱말 전체가 고유명사나 파생어인가 → '' | proper | prefix | suffix. 고유명사 → 전철 파생 → 접미사 파생 순으로 본다.
    v: 판정 dict 에서 proper (bool) · listed (bool) · derivation (분석기로 모은 [{kind: insep | sep | suffix, affix, base}, …])만 읽는다."""
    p = {**DEFAULT, **params}
    if p["proper"] and v.get("proper"):
        return "proper"
    if p["lexicon_wins"] and v.get("listed"):
        return ""
    kinds = {d["kind"] for d in v.get("derivation", ())}
    if kinds & set(p["prefix"]):
        return "prefix"
    if p["suffix"] and "suffix" in kinds:
        return "suffix"
    return ""


def page_ok(v: dict, **params: object) -> bool:
    """페이지의 판정 '합성어 맞음' (3단계): 파생어·고유명사가 아니고(derived_reason), 분해가 요소 검사와 낱말 전체 검사를 통과한다(word_ok).
    v 는 분해가 있는 판정 dict (elements · word_zipf · route · proper · derivation)."""
    return not derived_reason(v, **params) and word_ok(v["elements"], v["word_zipf"], v["route"], **params)


def typo_neighbor(v: dict, **params: object) -> dict | None:
    """철자 검사(5단계)에 걸리게 하는 이웃 → {form, z, edit, tail: 끝 글자 이웃인가} | None.
    v: 판정 dict 에서 word_zipf · in_lexicon · route · near 만 읽는다
       (near = verify/typo.summarize 가 고른 이웃: {"inner": {form, z, edit} | None, "tail": {form, z, edit, infl} | None} | None).
    낱말이 말뭉치에 있거나(빈도 지수 > 0) 합성어 사전에 통째로 있으면 존재하는 낱말이므로 보지 않는다.
    안쪽 이웃이 먼저이고, 끝 글자 이웃은 어미만 다른 꼴(infl)이 아닐 때만 센다(typo_tail)."""
    p = {**DEFAULT, **params}
    if p["typo_z"] is None or v["word_zipf"] > 0 or v.get("in_lexicon") or v.get("route") not in p["typo_routes"]:
        return None
    near = v.get("near") or {}
    inner, tail = near.get("inner"), near.get("tail")
    if inner and inner["z"] >= p["typo_z"]:
        return {"form": inner["form"], "z": inner["z"], "edit": inner["edit"], "tail": False}
    if p["typo_tail"] and tail and not tail.get("infl", True) and tail["z"] >= p["typo_z"]:
        return {"form": tail["form"], "z": tail["z"], "edit": tail["edit"], "tail": True}
    return None


def typo_reason(v: dict, **params: object) -> str:
    """철자 검사(5단계): 낱말이 오타로 보이는가 → '' | typo."""
    return "typo" if typo_neighbor(v, **params) else ""


def near_hint(v: dict, **params: object) -> dict | None:
    """화면에 안내할 '글자 하나만 다른 말뭉치 낱말' → {form, z, edit, tail: 끝 글자 이웃인가} | None. 판정을 바꾸지 않는다.
    낱말이 말뭉치에도 합성어 사전에도 없을 때, 빈도 지수가 문턱(hint_z) 이상인 이웃을 안쪽 편집 → 끝 글자 편집 순으로 고른다.
    어미만 다른 꼴(굴절형)인 끝 글자 이웃은 안내하지 않는다(오타가 아니라 같은 낱말의 다른 꼴이다).
    철자 검사에 걸린 낱말(typo)이면 문턱과 무관하게 걸리게 한 이웃을 돌려준다."""
    p = {**DEFAULT, **params}
    if v["word_zipf"] > 0 or v.get("in_lexicon"):
        return None
    hit = typo_neighbor(v, **params)
    if hit or p["hint_z"] is None:
        return hit
    near = v.get("near") or {}
    for slot in ("inner", "tail"):
        nb = near.get(slot)
        if nb and nb["z"] >= p["hint_z"] and not (slot == "tail" and nb.get("infl", True)):
            return {"form": nb["form"], "z": nb["z"], "edit": nb["edit"], "tail": slot == "tail"}
    return None


def cut_points(elements: list[dict], word: str) -> set[int] | None:
    """분해가 낱말을 가른 자리(연결요소까지 지난 글자 위치)들. 조각 길이의 합이 낱말과 다르면(셀 수 없으면) None."""
    pos, out = 0, set()
    for e in elements[:-1]:
        pos += len(e["text"]) + len(e["link"])
        out.add(pos)
    return out if elements and pos + len(elements[-1]["text"]) == len(word) else None


def syllable_fit(elements: list[dict], word: str, syll: list[list[str]]) -> bool:
    """나눈 자리가 모두 사전의 음절 경계인가. 음절 나눔이 여럿 적혀 있으면 하나에만 맞아도 된다. 음절 나눔이 없거나 나눈 자리를 셀 수 없으면 True."""
    cuts = cut_points(elements, word)
    if not syll or cuts is None:
        return True
    for variant in syll:
        pos, pts = 0, set()
        for s in variant[:-1]:
            pos += len(s)
            pts.add(pos)
        if cuts <= pts:
            return True
    return False


def is_loan(v: dict, **params: object) -> bool:
    """사전의 어원란이 이 낱말을 차용어라고 적었는가 (6단계). 합성어 사전에 통째로 있는 낱말은 보지 않는다."""
    p = {**DEFAULT, **params}
    look = v.get("wikt")
    if not look or not p["loan"] or v.get("in_lexicon"):
        return False
    return look["loan"] == "strict" or (p["loan"] == "broad" and look["loan"] == "from")


def lookup_reason(v: dict, **params: object) -> str:
    """사전 조회(6단계): '' | loan(어원란이 차용어라고 적음) | syllable(나눈 자리가 사전의 음절 경계가 아님).
    v: 판정 dict 에서 wikt({"head", "loan": strict | from | '', "syll": [음절 나눔 …]} | None) · in_lexicon · word · elements 만 읽는다."""
    p = {**DEFAULT, **params}
    look = v.get("wikt")
    if not look or v.get("in_lexicon"):
        return ""
    if is_loan(v, **params):
        return "loan"
    if p["syllable"] and v.get("elements") and not syllable_fit(v["elements"], v["word"], look["syll"]):
        return "syllable"
    return ""


def stage5_ok(v: dict, **params: object) -> bool:
    """5단계까지의 '합성어 맞음' (사전 조회 넣기 전): 4단계까지의 판정(page_ok)을 통과하고 오타로 보이지 않는다(typo_reason).
    음절 경계에서 다시 나눈 낱말(v["resplit"])은 다시 나누기 전의 분해도 통과했던 낱말이라 여기서도 참이다."""
    return page_ok(v, **params) and not typo_reason(v, **params)


def final_ok(v: dict, **params: object) -> bool:
    """지금 페이지의 '합성어 맞음' (6단계): 5단계까지의 판정(stage5_ok)을 통과하고 사전 조회에 걸리지 않는다(lookup_reason).
    v 는 분해가 있는 판정 dict. page_ok 는 분해가 적절한가를, 철자 검사는 낱말이 존재하는 말인가를, 사전 조회는 사전이 그 낱말을 어떻게 적었는가를 본다."""
    return stage5_ok(v, **params) and not lookup_reason(v, **params)
