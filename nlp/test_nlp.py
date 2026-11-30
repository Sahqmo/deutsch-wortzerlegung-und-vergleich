"""오프라인 단위 테스트(번역기 호출 없음): python -m unittest test_nlp"""

import unittest

from german import decompose_de
from targets import decompose_ja, decompose_en_rules, decompose_ko, hanja_reading_matches, looks_like_transliteration, _split_loan
from translator import GtxTranslator


def lemmas(units):
    return [[m.lemma for m in u.morphemes] for u in units]


def units_roles(word):
    units, _ = decompose_de(word)
    return [m.role for u in units for m in u.morphemes]


class LexiconBuildTests(unittest.TestCase):
    """Wiktionary 어원 문장 → 분해 사전. 사전 파일(lexicon.sqlite) 없이도 돌아간다."""

    def test_parse_and_align_with_link(self):
        from build_lexicon import align, parse_etymology

        et = "Determinativkompositum, zusammengesetzt aus den Substantiven Bund und Anwaltschaft sowie dem Fugenelement -es"
        parts, links = parse_etymology(et)
        self.assertEqual((parts, links), (["Bund", "Anwaltschaft"], ["es"]))
        self.assertEqual(align("Bundesanwaltschaft", parts, links), (["Bund", "Anwaltschaft"], ["es"]))

    def test_align_stem_changes(self):
        from build_lexicon import align

        self.assertEqual(align("Grenzkosten", ["Grenze", "Kosten"], []), (["Grenz", "Kosten"], []))  # 어미 e 탈락
        self.assertEqual(align("Gänsefeder", ["Gans", "Feder"], ["e"]), (["Gäns", "Feder"], ["e"]))  # 움라우트
        self.assertEqual(align("Krankenhaus", ["Kranker", "Haus"], ["en"]), (["Krank", "Haus"], ["en"]))  # 형용사 명사화형

    def test_parse_ignores_grammar_words_and_alternatives(self):
        from build_lexicon import parse_etymology

        et = "Determinativkompositum aus dem gebundenen Lexem neo- und dem Substantiv Barock"
        self.assertEqual(parse_etymology(et)[0], ["neo", "Barock"])
        # 'oder' 뒤의 다른 해석은 버린다
        et = "Determinativkompositum aus dem Adjektiv lokal und dem Substantiv Patriotismus oder Ableitung von Lokalpatriot"
        self.assertEqual(parse_etymology(et)[0], ["lokal", "Patriotismus"])
        self.assertIsNone(parse_etymology("Ableitung von Wissenschaft mit dem Derivatem -ler"))

    def test_parse_derivation_extracts_only_affix_marks(self):
        from build_lexicon import parse_derivation

        self.assertEqual(parse_derivation("Ableitung von Wissenschaft mit dem Derivatem -ler"), ([], ["ler"]))
        self.assertEqual(parse_derivation("Ableitung zu verbindlich mit dem Präfix un-"), (["un"], []))
        self.assertEqual(parse_derivation("Ableitung zu Verb verschandeln mit dem Suffix (Derivatem) -ung"), ([], ["ung"]))
        self.assertIsNone(parse_derivation("Konversion des Verbstamms von vergleichen zum Substantiv"))

    def test_align_rejects_mismatch(self):
        from build_lexicon import align

        self.assertIsNone(align("Haustür", ["Wasser", "Bahn"], []))


class LexiconLookupTests(unittest.TestCase):
    """사전 파일이 있을 때만 (python build_lexicon.py 로 만든다)."""

    @classmethod
    def setUpClass(cls):
        from lexicon import available

        if not available():
            raise unittest.SkipTest("lexicon.sqlite 없음")

    def test_rare_compound_resolved_by_lexicon(self):
        # 규칙(CharSplit)만으로는 통째로 남던 말
        for w in ("Amalgamfüllung", "Teuerungsrate", "Differentialgleichung", "Beregnungsanlage"):
            units, _ = decompose_de(w)
            self.assertEqual(len(units), 2, w)

    def test_derivation_lexicon_adds_foreign_suffixes(self):
        # 규칙의 접사 표에는 없는 -ismus, -ator 도 사전에 적힌 대로 접미사가 된다
        for w, suffix in [("Kolonialismus", "-ismus"), ("Initiator", "-ator"), ("Praktikant", "-ant")]:
            morphs = [m for u in decompose_de(w)[0] for m in u.morphemes]
            self.assertEqual(morphs[-1].surface, suffix, w)
            self.assertEqual(morphs[-1].role, "suffix", w)
        # 어간 기본형 복원은 접미사 종류를 따른다 (-schaft 는 명사 어간)
        self.assertEqual([m.lemma for m in decompose_de("Gesellschaft")[0][0].morphemes], ["Geselle", "-schaft"])

    def test_lexicon_lemma_hint_used(self):
        units, links = decompose_de("Gänsefeder")
        self.assertEqual([m.lemma for u in units for m in u.morphemes], ["Gans", "Feder"])
        self.assertEqual(links, ["e"])


class EnglishLexiconTests(unittest.TestCase):
    """영어 사전 파일이 있을 때만 (python build_lexicon.py 로 만든다)."""

    @classmethod
    def setUpClass(cls):
        from lexicon import lookup_english

        if lookup_english("fearful") is None:
            raise unittest.SkipTest("영어 사전 없음")

    def parts(self, word):
        from targets import decompose_en_rules

        return [[m.surface for m in u.morphemes] for u in decompose_en_rules(word)]

    def test_inner_affixes_found_by_recursion(self):
        # fearfulness = fearful + -ness, fearful = fear + -ful
        self.assertEqual(self.parts("fearfulness"), [["fear", "-ful", "-ness"]])

    def test_common_fused_words_stay_whole(self):
        for w in ("happy", "report", "carpet", "detail"):
            self.assertEqual(len(self.parts(w)[0]), 1, w)

    def test_compound_parts_become_units(self):
        self.assertEqual(self.parts("arrowlike"), [["arrow"], ["like"]])

    def test_lexicon_adds_splits_rules_miss(self):
        # 규칙(접미사 표·접두사 표)만으로는 통째로 남던 말
        self.assertEqual(self.parts("cannonry"), [["cannon", "-ry"]])
        self.assertEqual(self.parts("unionistic"), [["union", "-istic"]])
        self.assertEqual(self.parts("sadness"), [["sad", "-ness"]])

    def test_learned_affixes_split_rare_words(self):
        # 사전에서 배운 접사 + 남는 부분이 자유 단어
        self.assertEqual(self.parts("semibenevolent"), [["semi", "benevolent"]])

    def test_inflected_homograph_entry_does_not_win(self):
        # resting 은 사전에 re- + sting 으로도 있지만 rest + -ing 으로 읽는다
        self.assertEqual(self.parts("resting"), [["rest", "-ing"]])


class GermanTests(unittest.TestCase):
    def test_compound_with_link(self):
        units, links = decompose_de("Abfahrtszeit")
        self.assertEqual(lemmas(units), [["ab", "Fahrt"], ["Zeit"]])
        self.assertEqual(links, ["s"])

    def test_agent_suffix_restores_infinitive(self):
        units, _ = decompose_de("Kugelschreiber")
        self.assertEqual(lemmas(units), [["Kugel"], ["schreiben", "-er"]])

    def test_compound_whose_tail_is_a_derived_word(self):
        # Bundes + Anwalt+schaft : 뒷 요소 Anwaltschaft 는 사전 빈도가 낮지만 '어간 + -schaft' 로 설명된다
        units, links = decompose_de("Bundesanwaltschaft")
        self.assertEqual(lemmas(units), [["Bund"], ["Anwalt", "-schaft"]])
        self.assertEqual(links, ["es"])
        # 이미 잘 풀리던 말이 어간이 짧은 우연한 분해(Mit+Gliedschaft, Nach+Barschaft)로 망가지지 않는다
        self.assertEqual(len(decompose_de("Mitgliedschaft")[0]), 1)  # Mit | Gliedschaft 로 갈라지지 않는다 (사전이 있으면 mit + Glied + -schaft)
        self.assertEqual(lemmas(decompose_de("Nachbarschaftshilfe")[0])[0], ["Nachbar", "-schaft"])

    def test_affix_tables_split_prefix_and_suffix_stacks(self):
        # 접두사·접미사를 데이터로 두고, 접사를 뗀 나머지가 실제 단어일 때 쪼갠다. 접사는 여러 겹도 가능
        def parts(w):
            units, _ = decompose_de(w)
            return [[m.surface for m in u.morphemes] for u in units]

        self.assertEqual(parts("unverbindlich"), [["un", "ver", "bind", "-lich"]])
        self.assertEqual(parts("Verbindung"), [["ver", "Bind", "-ung"]])
        self.assertEqual(parts("Entwicklung"), [["ent", "Wickl", "-ung"]])
        self.assertEqual(parts("Lehrerin"), [["Lehr", "-er", "-in"]])
        self.assertEqual(parts("Wissenschaftler"), [["Wissen", "-schaft", "-ler"]])
        self.assertEqual(parts("dankbar"), [["dank", "-bar"]])
        self.assertEqual(parts("hilflos"), [["hilf", "-los"]])
        # 합성어 분해가 접두사를 따로 떼어도 뒤 요소에 접두사로 붙는다
        self.assertEqual(parts("Vergleich"), [["ver", "Gleich"]])
        self.assertEqual(units_roles("Vergleich"), ["prefix", "root"])

    def test_affix_tables_do_not_split_accidental_matches(self):
        for w in ("Zeitung", "Finger", "Nachbar", "Verein", "Mutter", "Termin", "Datei", "Polizei", "Berg", "Bett", "Besen", "Mädchen", "Essig"):
            self.assertEqual(sum(len(u.morphemes) for u in decompose_de(w)[0]), 1, w)
        self.assertEqual(lemmas(decompose_de("Nachbarschaft")[0]), [["Nachbar", "-schaft"]])

    def test_simplex_not_split(self):
        for w in ("Haus", "Schmetterling", "Zeitung", "Finger"):
            self.assertEqual(len(decompose_de(w)[0]), 1, w)

    def test_prefix_umlaut_stem_and_suffix(self):
        # ungefährlich = un + gefähr(← Gefahr) + -lich  (CharSplit 이 'Ungefähr + lich'로 끊던 것)
        units, _ = decompose_de("ungefährlich")
        self.assertEqual([[m.lemma for m in u.morphemes] for u in units], [["un", "Gefahr", "-lich"]])
        self.assertEqual([m.role for m in units[0].morphemes], ["prefix", "root", "suffix"])

    def test_gesellschaft_is_geselle_plus_schaft(self):
        # 어간 Geselle 는 흔하지 않아서 예전엔 분해하지 못했다 (+e 복원 + -schaft 의 낮은 문턱)
        units, _ = decompose_de("Gesellschaft")
        self.assertEqual([[m.lemma for m in u.morphemes] for u in units], [["Geselle", "-schaft"]])

    def test_derivational_tail_is_not_a_compound_part(self):
        for w in ("Freundschaft", "Gesundheit", "Möglichkeit"):
            units, _ = decompose_de(w)
            self.assertEqual(len(units), 1, w)  # 한 단어 안의 어근 + 접미사
            self.assertEqual(units[0].morphemes[-1].role, "suffix", w)

    def test_derivational_tail_attached(self):
        units, _ = decompose_de("Gesundheit")
        self.assertEqual(len(units), 1)


class TargetTests(unittest.TestCase):
    """영어 규칙(접두사·접미사 표) 테스트. 사전 파일의 영향을 받지 않도록 영어 사전 조회를 끈다."""

    @classmethod
    def setUpClass(cls):
        import targets

        cls._orig_lookup = targets.lookup_english
        cls._orig_affixes = targets.english_affixes
        targets.lookup_english = lambda w: None
        targets.english_affixes = lambda: ([], [])  # 사전에서 배운 접사도 끄고 정적 표만 시험한다

    @classmethod
    def tearDownClass(cls):
        import targets

        targets.lookup_english = cls._orig_lookup
        targets.english_affixes = cls._orig_affixes

    def test_static_prefix_table_works_without_lexicon(self):
        # re-, con-/com-, dis- 와 그리스·게르만계 접두사가 사전 파일 없이도 동작한다
        def parts(w):
            return [m.surface for m in decompose_en_rules(w)[0].morphemes]

        for w, expect in [
            ("reconstruct", ["re", "construct"]), ("condense", ["con", "dense"]), ("disagree", ["dis", "agree"]),
            ("underestimate", ["under", "estimate"]), ("nonexistent", ["non", "existent"]), ("multicultural", ["multi", "cultural"]),
            ("pseudoscience", ["pseudo", "science"]), ("counterproductive", ["counter", "productive"]), ("extraordinary", ["extra", "ordinary"]),
            ("triangle", ["tri", "angle"]), ("photosynthesis", ["photo", "synthesis"]), ("deactivate", ["de", "activate"]),
        ]:
            self.assertEqual(parts(w), expect, w)
        # 굳어진 흔한 단어와 우연한 일치는 그대로
        for w in ("international", "exchange", "import", "inch", "image", "combine", "common", "reason", "report"):
            self.assertEqual(len(parts(w)), 1, w)

    def test_hanja_reading(self):
        self.assertEqual(hanja_reading_matches("출발", "出発"), ["出", "発"])
        self.assertEqual(hanja_reading_matches("이상", "理想"), ["理", "想"])  # 두음법칙
        self.assertIsNone(hanja_reading_matches("장갑", "手袋"))
        self.assertIsNotNone(hanja_reading_matches("운전면허증", "運転免許証"))  # 証(정)은 證(증)의 신자체

    def test_transliteration(self):
        self.assertTrue(looks_like_transliteration("볼펜", "ボールペン"))
        self.assertTrue(looks_like_transliteration("컴퓨터", "コンピューター"))
        self.assertFalse(looks_like_transliteration("책상", "デスク"))
        self.assertFalse(looks_like_transliteration("접근", "アクセス"))

    def test_loan_split(self):
        self.assertEqual(_split_loan("볼펜", "ボールペン"), [("볼", "ボール"), ("펜", "ペン")])

    def test_japanese(self):
        self.assertEqual([u.text for u in decompose_ja("ボールペン")], ["ボール", "ペン"])
        self.assertEqual([u.text for u in decompose_ja("手袋")], ["手", "袋"])
        self.assertEqual([u.text for u in decompose_ja("出発時間")], ["出発", "時間"])

    def test_japanese_sino_is_word_level(self):
        # 한어는 글자가 아니라 단어 단위 형태소 (한국어 한자어와 같은 깊이)
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("病院")], [["病院"]])
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("出発時間")], [["出発"], ["時間"]])
        self.assertEqual([[(m.surface, m.role) for m in u.morphemes] for u in decompose_ja("冷蔵庫")], [[("冷蔵", "root"), ("庫", "suffix")]])

    def test_japanese_short_sino_word_is_split_into_characters(self):
        # 한국어와 같은 정책: 띄어쓰기 없는 한 단어이고 한자 2~3글자면 한자 한 글자씩 (split_chars 를 켠 경우만)
        chars = lambda w: [[m.surface for m in u.morphemes] for u in decompose_ja(w, split_chars=True)]
        self.assertEqual(chars("病院"), [["病"], ["院"]])
        self.assertEqual(chars("出発時間"), [["出発"], ["時間"]])  # 여러 단어면 단어 단위
        self.assertEqual(chars("今日"), [["今日"]])  # 和語 는 그대로
        self.assertEqual(chars("手袋"), [["手"], ["袋"]])
        # 한자가 아닌 어미(な)가 붙어도 어근이 2글자 한어면 글자별, 한자 접미사(庫·的)가 붙으면 단어 단위
        self.assertEqual([[(m.surface, m.role) for m in u.morphemes] for u in decompose_ja("不快な", split_chars=True)], [[("不", "root")], [("快", "root"), ("な", "suffix")]])
        self.assertEqual(chars("冷蔵庫"), [["冷蔵", "庫"]])

    def test_japanese_okurigana_compounds_split(self):
        # 활용한 모양의 읽기(取り=トリ)로 비교해야 오쿠리가나 합성어가 쪼개진다
        for whole, parts in [("取り消し", ["取り", "消し"]), ("払い戻し", ["払い", "戻し"]), ("回り道", ["回り", "道"]), ("申し込み", ["申し", "込み"])]:
            self.assertEqual([u.text for u in decompose_ja(whole)], parts, whole)

    def test_japanese_non_compositional_stay_whole(self):
        for w in ("今日", "大人", "田舎", "彼女", "時計", "八百屋"):
            self.assertEqual(len(decompose_ja(w)), 1, w)

    def test_japanese_na_ending_is_suffix(self):
        # 無害+な : 형용동사의 어미 な 를 접미사 형태소로 (독일어 -lich 와 짝지어진다)
        ms = decompose_ja("無害な")[0].morphemes
        self.assertEqual([(m.surface, m.role) for m in ms], [("無害", "root"), ("な", "suffix")])

    def test_japanese_i_adjective_stays_whole(self):
        # 美し+い 처럼 활용 꼬리를 떼지 않는다 (명사 토큰만 훈독 합성어로 쪼갠다)
        for w in ("美しい", "明るい"):
            self.assertEqual([u.text for u in decompose_ja(w)], [w])

    def test_japanese_katakana_tagged_as_symbol_is_kept(self):
        # UniDic 이 ガンマ 를 '記号'로 분류해서 가타카나 단어가 통째로 사라지던 문제
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("ガンマ線")], [["ガンマ", "線"]])
        self.assertEqual(decompose_ja("ガンマ線")[0].morphemes[0].origin, "loan")
        # 구두점은 여전히 건너뛴다
        self.assertEqual([u.text for u in decompose_ja("ボール、ペン")], ["ボール", "ペン"])

    def test_japanese_native_and_loan_unchanged(self):
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("手袋")], [["手"], ["袋"]])
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("ボールペン")], [["ボール"], ["ペン"]])
        # 숙자훈(어종 和)은 글자별로 쪼개지 않는다
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("今日")], [["今日"]])

    def test_english_latin_prefix(self):
        # 독일어 ab+fahr+t 와 같은 깊이: 접두사 + 어근 + 접미사
        self.assertEqual([(m.surface, m.role) for m in decompose_en_rules("departure")[0].morphemes],
                         [("de", "prefix"), ("part", "root"), ("-ure", "suffix")])
        # 굳어진 흔한 단어·남는 부분이 단어가 아닌 경우는 그대로
        for w in ("report", "carpet", "hospital", "reason", "detail"):
            self.assertEqual(len(decompose_en_rules(w)[0].morphemes), 1, w)

    def test_english_latin_greek_roots(self):
        # Vergleich = ver+gleich 와 같은 깊이: comparison = com + par(e) + -ison
        def parts(w):
            return [m.surface for m in decompose_en_rules(w)[0].morphemes]

        self.assertEqual(parts("comparison"), ["com", "par", "-ison"])
        self.assertEqual(parts("compare"), ["com", "pare"])
        self.assertEqual(parts("description"), ["de", "script", "-ion"])
        self.assertEqual(parts("prediction"), ["pre", "dict", "-ion"])
        self.assertEqual(parts("expression"), ["ex", "press", "-ion"])
        self.assertEqual(parts("different"), ["dif", "fer", "-ent"])
        self.assertEqual(parts("telephone"), ["tele", "phone"])
        self.assertEqual(parts("biology"), ["bio", "logy"])
        self.assertEqual(decompose_en_rules("comparison")[0].morphemes[0].role, "prefix")
        # 접두사 구조가 아닌 -ion/-ent 는 접미사로 떼지 않는다
        for w in ("million", "passion", "student", "parent", "company", "problem", "present", "content", "pattern", "moment"):
            self.assertEqual(len(decompose_en_rules(w)[0].morphemes), 1, w)

    def test_english_suffix_restores_enter(self):
        # entrance = enter + -ance : 접미사를 떼면 e 가 -er 자리에서 밀려난다
        ms = decompose_en_rules("entrance")[0].morphemes
        self.assertEqual([(m.surface, m.lemma, m.role) for m in ms], [("entr", "enter", "root"), ("-ance", "-ance", "suffix")])
        self.assertIn(decompose_en_rules("central")[0].morphemes[0].lemma, ("center", "centre"))
        # 기존 복원은 그대로
        self.assertEqual([m.lemma for m in decompose_en_rules("importance")[0].morphemes], ["import", "-ance"])
        self.assertEqual([m.lemma for m in decompose_en_rules("closure")[0].morphemes][0], "close")
        # 모음 뒤의 r 은 건드리지 않는다
        self.assertEqual(len(decompose_en_rules("general")[0].morphemes), 1)

    def test_english_adjective_suffixes(self):
        for w, parts in [("harmless", ["harm", "-less"]), ("dangerous", ["danger", "-ous"]), ("careful", ["care", "-ful"])]:
            self.assertEqual([m.surface for m in decompose_en_rules(w)[0].morphemes], parts, w)
        # happiness = happy + -ness (i → y 복원)
        ms = decompose_en_rules("happiness")[0].morphemes
        self.assertEqual([(m.lemma, m.role) for m in ms], [("happy", "root"), ("-ness", "suffix")])
        # 접미사 단어를 합성어로 쪼개지 않는다: 하나의 단위(unit) 안의 어근+접미사
        self.assertEqual(len(decompose_en_rules("hopeless")), 1)

    def test_english(self):
        self.assertEqual([u.text for u in decompose_en_rules("ballpoint pen")], ["ball", "point", "pen"])
        self.assertEqual([u.text for u in decompose_en_rules("carpet")], ["carpet"])
        self.assertEqual([m.surface for m in decompose_en_rules("departure")[0].morphemes], ["de", "part", "-ure"])


if __name__ == "__main__":
    unittest.main()


class CandidateTests(unittest.TestCase):
    """한자어의 경계 조합 후보 (화면 쪽에서 점수가 가장 높은 것을 고른다)."""

    def test_compositions(self):
        from targets import _compositions

        self.assertEqual(_compositions(2), [[(0, 2)], [(0, 1), (1, 2)]])
        self.assertEqual(len(_compositions(3)), 4)
        self.assertEqual(len(_compositions(4)), 8)
        self.assertIn([(0, 1), (1, 3)], _compositions(3))  # 냉 | 장고

    def test_japanese_candidates_cover_all_boundaries(self):
        from targets import ja_candidates

        cands = [[u.text for u in c] for c in ja_candidates("冷蔵庫")]
        self.assertIn(["冷", "蔵庫"], cands)
        self.assertIn(["冷蔵", "庫"], cands)
        self.assertIn(["冷蔵庫"], cands)
        self.assertEqual(ja_candidates("ボールペン"), [])  # 한자어가 아니면 후보를 만들지 않는다
        self.assertEqual(ja_candidates("真空清掃機"), [])  # 5글자 이상은 후보가 너무 많아 만들지 않는다

    def test_korean_candidates_use_hanja(self):
        from targets import ko_candidates

        tr = GtxTranslator()
        cands = ko_candidates("냉장고", tr)
        self.assertIn(["냉", "장고"], [[u.text for u in c] for c in cands])
        first = next(c for c in cands if [u.text for u in c] == ["냉", "장고"])
        self.assertEqual(first[1].morphemes[0].lemma, "蔵庫")  # 한자로 번역 조회한다
        self.assertEqual(ko_candidates("볼펜", tr), [])


class MultiWordSinoTests(unittest.TestCase):
    """번역기 호출이 필요한 테스트(캐시가 있으면 오프라인으로도 통과). 단어 경계는 일본어 분석기로 얻는다."""

    @classmethod
    def setUpClass(cls):
        cls.tr = GtxTranslator()

    def groups(self, word):
        return [[m.surface for m in u.morphemes] for u in decompose_ko(word, self.tr)]

    def test_vacuum_cleaner_is_three_words(self):
        self.assertEqual(self.groups("진공청소기"), [["진공"], ["청소"], ["기"]])

    def test_prefix_syllable_not_dropped(self):
        self.assertEqual(self.groups("대학교"), [["대"], ["학교"]])

    def test_short_single_word_is_split_into_characters(self):
        # 입력 전체가 띄어쓰기 없는 한 단어이고 2~3글자면 한자 한 글자씩. 띄어쓴 말·여러 단어가 이어진 말은 단어 단위 그대로
        self.assertEqual(self.groups("병원"), [["병"], ["원"]])
        self.assertEqual(self.groups("출발 시간"), [["출발"], ["시간"]])
        self.assertEqual(self.groups("세탁기"), [["세탁"], ["기"]])

    def test_loan_plus_sino_hybrids_split_by_script(self):
        # 일본어 번역의 가타카나·한자 혼합 표기(マイクロ波)로 외래어 구간 · 한자 구간을 나눈다. 예전엔 마이크 | 로파 로 갈라졌다
        for w, expect in [
            ("마이크로파", [["마이크로"], ["파"]]),
            ("전자레인지", [["전자"], ["레인지"]]),
            ("컴퓨터실", [["컴퓨터"], ["실"]]),
            ("감마선", [["감마"], ["선"]]),
            ("테니스장", [["테니스"], ["장"]]),
            ("골프장", [["골프"], ["장"]]),
        ]:
            self.assertEqual(self.groups(w), expect, w)
        us = decompose_ko("마이크로파", self.tr)
        self.assertEqual([u.morphemes[0].origin for u in us], ["loan", "sino"])
        self.assertEqual(us[1].morphemes[0].lookup_text, "波")  # 한자로 번역 조회한다

    def test_loan_split_uses_pronunciation_not_proportion(self):
        from targets import _split_loan

        self.assertEqual(_split_loan("스마트폰", "スマートフォン"), [("스마트", "スマート"), ("폰", "フォン")])
        self.assertEqual(_split_loan("볼펜", "ボールペン"), [("볼", "ボール"), ("펜", "ペン")])
        self.assertEqual(_split_loan("마이크로웨이브", "マイクロウェーブ"), [("마이크로", "マイクロ"), ("웨이브", "ウェーブ")])
        self.assertEqual(_split_loan("핸드백", "ハンドバッグ"), [("핸드백", "ハンドバッグ")])  # 가타카나가 한 덩어리면 그대로

    def test_hybrid_rule_leaves_other_words_alone(self):
        # 혼합 표기가 아니면(고유어가 섞이거나 순수 외래어) 지금처럼 한 덩어리 / 기존 분석
        self.assertEqual(self.groups("비닐봉지"), [["비닐봉지"]])
        self.assertEqual(self.groups("스마트폰"), [["스마트"], ["폰"]])  # 외래어끼리: 발음 뼈대로 경계를 고른다 (예전엔 스마 | 트폰 이 될 뻔했다)
        self.assertEqual(self.groups("라디오파"), [["라디오"], ["파"]])
        self.assertEqual(self.groups("프라이팬"), [["프라이팬"]])

    def test_adjective_ending_is_suffix(self):
        # 어근이 2글자 한자어면 한자 단위: 무 | 해+한(하+ㄴ), 불 | 쾌+한. -적 은 한자 접미사라 부정 + 적 그대로
        self.assertEqual([[(m.surface, m.role) for m in u.morphemes] for u in decompose_ko("무해한", self.tr)], [[("무", "root")], [("해", "root"), ("한", "suffix")]])
        self.assertEqual([[(m.surface, m.role) for m in u.morphemes] for u in decompose_ko("불쾌한", self.tr)], [[("불", "root")], [("쾌", "root"), ("한", "suffix")]])
        self.assertEqual([[(m.surface, m.role) for m in u.morphemes] for u in decompose_ko("부정적인", self.tr)], [[("부정", "root"), ("적", "suffix")]])

    def test_matches_japanese_depth(self):
        # 같은 단어를 한국어/일본어가 같은 개수의 단위·형태소로 본다
        self.assertEqual(self.groups("냉장고"), [["냉장", "고"]])
        self.assertEqual([[m.surface for m in u.morphemes] for u in decompose_ja("冷蔵庫")], [["冷蔵", "庫"]])


class AlignmentTests(unittest.TestCase):
    """번역기 캐시를 쓰는 통합 테스트."""

    @classmethod
    def setUpClass(cls):
        from pipeline import analyze

        cls.tr = GtxTranslator()
        cls.analyze = staticmethod(analyze)

    def target(self, word, lang):
        a = self.analyze(word, self.tr)
        return next(t for t in a["targets"] if t["lang"] == lang)

    def test_sino_word_aligns_one_to_one(self):
        # 세탁 = wasch, 기 = Maschine : 글자 단위로 쪼개지 않으니 '추가' 요소가 남지 않는다
        ko = self.target("Waschmaschine", "ko")
        self.assertEqual([g["relation"] for g in ko["alignment"]].count("added"), 0)
        self.assertEqual([g["target"] for g in ko["alignment"]], [[0], [1]])

    def test_single_german_unit_vs_multi_part_target_is_same_meaning(self):
        # 독일어가 한 단어(예: 파생어 Lehrer = Lehr+er)이고 대응어가 여러 요소면 뜻은 같음. (형태소 1개짜리 단어는 이제 진단 전에 멈추므로 align 을 직접 시험)
        from align import align
        from units import Morpheme, Unit

        class NoSignal:
            def lookup(self, *a, **k):
                return []

            lookup_pos = lookup

        de = [Unit("Lehrer", [Morpheme("Lehr", "lehren", role="root"), Morpheme("-er", "-er", role="suffix")])]
        target = [Unit("x", [Morpheme("x", "x", role="root")]), Unit("y", [Morpheme("y", "y", role="root")])]
        groups, _, _ = align(de, target, "en", NoSignal(), "Lehrer")
        self.assertEqual([g["relation"] for g in groups], ["same"])
        self.assertEqual(groups[0]["target"], [0, 1])

    def test_parallel_derivations_are_aligned_inside_the_unit(self):
        # Mehr+heit ↔ major+ity : 단위 전체를 '같은 뜻' 한 그룹으로 두지 않고 어근끼리 · 접미사끼리 짝짓는다
        from align import align
        from units import Morpheme, Unit

        class NoSignal:
            def lookup(self, *a, **k):
                return []

            lookup_pos = lookup

        de = [Unit("Mehrheit", [Morpheme("Mehr", "mehr", role="root"), Morpheme("-heit", "-heit", role="suffix")])]
        en = [Unit("majority", [Morpheme("major", "major", role="root", lang="en"), Morpheme("-ity", "-ity", role="suffix", lang="en")])]
        groups, _, _ = align(de, en, "en", NoSignal(), "Mehrheit")
        self.assertEqual([(g["de"], g["target"], g["relation"]) for g in groups], [([0], [0], "related"), ([1], [1], "same")])
        # 접미사 기능이 다르면(-heit ↔ -ful) 접미사도 related
        en2 = [Unit("x", [Morpheme("x", "x", role="root", lang="en"), Morpheme("-ful", "-ful", role="suffix", lang="en")])]
        g2, _, _ = align(de, en2, "en", NoSignal(), "Mehrheit")
        self.assertEqual(g2[1]["relation"], "related")

    def test_position_guesses_are_marked(self):
        # 번역 근거 없이 자리(핵심어/수식어)로만 짝지은 그룹에는 basis="position" 이 붙는다 (점수 쪽에서 의미 점수에 넣지 않는다)
        from align import align
        from units import Morpheme, Unit

        class NoSignal:
            def lookup(self, *a, **k):
                return []

            lookup_pos = lookup

        de = [Unit("Hand", [Morpheme("Hand", "Hand", role="root")]), Unit("Schuh", [Morpheme("Schuh", "Schuh", role="root")])]
        en = [Unit("x", [Morpheme("x", "x", role="root", lang="en")]), Unit("y", [Morpheme("y", "y", role="root", lang="en")])]
        groups, fallback, _ = align(de, en, "en", NoSignal(), "Handschuh")
        self.assertTrue(fallback)
        self.assertEqual([g.get("basis") for g in groups], ["position", "position"])

        # 파생어 단위 안에서는 증거 없는 어근만 추정이고, 접미사 짝은 뜻풀이 표로 정해서 추정이 아니다
        de2 = [Unit("Mehrheit", [Morpheme("Mehr", "mehr", role="root"), Morpheme("-heit", "-heit", role="suffix")])]
        en2 = [Unit("majority", [Morpheme("major", "major", role="root", lang="en"), Morpheme("-ity", "-ity", role="suffix", lang="en")])]
        groups2, _, _ = align(de2, en2, "en", NoSignal(), "Mehrheit")
        self.assertEqual([g.get("basis") for g in groups2], ["position", None])

    def test_evidence_strength_is_marked(self):
        # 번역 신호로 짝지은 그룹에는 근거 강도가 붙는다: 직접 번역에 서로가 있으면 direct, 영어 번역만 겹치면 pivot
        from align import align
        from units import Morpheme, Unit

        class Table:
            def __init__(self, rows):
                self.rows = rows

            def lookup(self, text, src, dst):
                return self.rows.get((text, src, dst), [])

            def lookup_pos(self, *a, **k):
                return {}

        de = [Unit("Hand", [Morpheme("Hand", "Hand", role="root")])]
        en = [Unit("hand", [Morpheme("hand", "hand", role="root", lang="en")])]
        direct = Table({("Hand", "de", "en"): ["hand"], ("hand", "en", "de"): ["Hand"]})
        groups, _, _ = align(de, en, "en", direct, "Handzz")
        self.assertEqual([(g["relation"], g.get("strength")) for g in groups], [("same", "direct")])

        ko = [Unit("손", [Morpheme("손", "손", role="root", lang="ko")])]
        pivot = Table({("Hand", "de", "ko"): ["팔"], ("Hand", "de", "en"): ["hand"], ("손", "ko", "de"): ["Arm"], ("손", "ko", "en"): ["hand"]})
        groups, _, _ = align(de, ko, "ko", pivot, "Handzz")
        self.assertEqual([(g["relation"], g.get("strength")) for g in groups], [("same", "pivot")])

        # 자리로만 짝지은 그룹에는 근거 강도를 붙이지 않는다
        none, _, _ = align(de, en, "en", Table({}), "Handzz")
        self.assertTrue(all("strength" not in g for g in none))

    def test_single_sino_word_vs_compound_is_merged_like_hospital(self):
        # hospital 은 한 단어라서 krank+Haus 와 한 그룹이 된다. 한국어 병원은 한자 한 글자씩(병|원)이라 krank = 病, Haus = 院 으로 짝지어진다
        en = self.target("Krankenhaus", "en")
        self.assertEqual([g["de"] for g in en["alignment"]], [[0, 1]])
        for lang in ("ko",):  # 일본어(病院)는 결과에서 일단 뺐다
            t = self.target("Krankenhaus", lang)
            self.assertEqual([g["de"] for g in t["alignment"]], [[0], [1]], lang)
            self.assertEqual([g["target"] for g in t["alignment"]], [[0], [1]], lang)

    def test_modifier_never_pairs_with_head_position(self):
        # Staub(수식어)가 핵심어 자리의 '기'(機)와 짝지어지던 문제
        ko = self.target("Staubsauger", "ko")
        words = [m["surface"] for m in ko["decomposition"]["morphemes"]]
        for g in ko["alignment"]:
            if g["de"] == [0] and g["target"]:
                self.assertNotIn("기", [words[i] for i in g["target"]])
        en = self.target("Staubsauger", "en")
        self.assertFalse(any(g["de"] == [0] and g["target"] for g in en["alignment"]))  # cleaner 와도 억지로 짝짓지 않는다

    def test_head_pairs_with_head(self):
        ko = self.target("Kugelschreiber", "ko")
        self.assertTrue(any(g["de"] == [1] and g["target"] == [1] for g in ko["alignment"]))  # Schreiber ~ 펜 (접사를 떼지 않아 Schreiber 가 한 요소)


class GlossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipeline import analyze

        cls.analyze = staticmethod(analyze)
        cls.tr = GtxTranslator()

    def glosses(self, word):
        a = self.analyze(word, self.tr)
        return {m["lemma"]: m["gloss"] for m in a["de"]["morphemes"]}

    def test_picks_common_sense_not_first_translator_hit(self):
        g = self.glosses("Kugelschreiber")
        self.assertEqual(g["Kugel"], "ball")  # 번역기 단독 조회는 bullet
        self.assertTrue(g["Schreiber"])  # 접사를 떼지 않아 요소가 Schreiber(예전엔 schreiben + -er)

    def test_noun_part(self):
        self.assertEqual(self.glosses("Staubsauger")["Staub"], "dust")

    def test_particles_use_curated_table(self):
        # Ein 을 번역기에 물으면 'A' (→ 한국어 '라') 가 나온다. 접두사로 판정되면 접사 표(PREFIX_GLOSS)의 뜻을 쓴다
        g = self.glosses("Eingang")
        self.assertEqual(g["ein"], "in")

    def test_glosses_are_english_except_grammar_suffixes(self):
        a = self.analyze("Kugelschreiber", self.tr)
        for m in a["de"]["morphemes"]:
            self.assertFalse(any("가" <= ch <= "힣" for ch in m["gloss"]) and m["role"] != "suffix", m)
        for t in a["targets"]:
            for m in t["decomposition"]["morphemes"]:
                self.assertFalse(any("가" <= ch <= "힣" for ch in m["gloss"]) and m["role"] != "suffix", (t["lang"], m))


class TranslatorParseTests(unittest.TestCase):
    """번역기 응답 해석 (오프라인)."""

    def test_pos_groups_and_flat_candidates(self):
        data = [
            [["A", "Ein", None]],  # 문장 번역 결과
            [["noun", ["gear", "passage"]], ["verb", ["go"]]],  # 사전 항목(품사별)
            None, None, None,
            [["Ein", None, [["One", 1]]]],  # 대체 번역
        ]
        flat, groups = GtxTranslator._parse(data)
        self.assertEqual(flat, ["A", "gear", "passage", "go", "One"])  # 중복 제거, 대표 번역이 맨 앞
        self.assertEqual(groups, {"noun": ["gear", "passage"], "verb": ["go"]})

    def test_missing_sections(self):
        flat, groups = GtxTranslator._parse([[["x", "y", None]], None])
        self.assertEqual((flat, groups), (["x"], {}))


class PosGlossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipeline import analyze

        cls.analyze = staticmethod(analyze)
        cls.tr = GtxTranslator()

    def gloss(self, word, lemma):
        a = self.analyze(word, self.tr)
        return next(m["gloss"] for m in a["de"]["morphemes"] if m["lemma"] == lemma)

    def test_noun_part_uses_noun_entries(self):
        # 번역기의 문장 번역(예: 'A', 'Um')이 아니라 같은 품사의 사전 항목에서 고른다
        self.assertEqual(self.gloss("Handschuh", "Schuh"), "shoe")
        self.assertEqual(self.gloss("Regenschirm", "Schirm"), "umbrella")

    def test_adjective_part(self):
        self.assertEqual(self.gloss("Krankenhaus", "krank"), "sick")


class NormalizeInputTests(unittest.TestCase):
    def test_case_follows_part_of_speech(self):
        from pipeline import normalize_input as n

        # 전부 대문자: 명사는 앞 글자만 대문자, 그 밖에는 전부 소문자
        self.assertEqual(n("KRANKENHAUS"), "Krankenhaus")
        self.assertEqual(n("UNVERBINDLICH"), "unverbindlich")
        self.assertEqual(n("GESUND"), "gesund")
        self.assertEqual(n("SCHREIBEN"), "schreiben")  # 동사는 명사로 보지 않는다
        # 전부 소문자인 명사는 앞 글자를 대문자로, 형용사·동사는 그대로
        self.assertEqual(n("krankenhaus"), "Krankenhaus")
        self.assertEqual(n("  haus "), "Haus")
        self.assertEqual(n("unverbindlich"), "unverbindlich")
        self.assertEqual(n("schreiben"), "schreiben")
        # 이미 섞여 있으면 손대지 않는다
        self.assertEqual(n("Krankenhaus"), "Krankenhaus")


class UnsplittableWordTests(unittest.TestCase):
    """더 쪼갤 수 없는 단일 단어는 번역기를 부르지 않고 멈춘다."""

    class ExplodingTranslator:
        def lookup(self, *a, **k):
            raise AssertionError("번역기를 부르면 안 된다")

        lookup_pos = lookup

    def run_word(self, word):
        from pipeline import analyze

        return analyze(word, self.ExplodingTranslator())

    def test_simplex_words_stop_early(self):
        for w in ("Zeitung", "Haus", "Bibliothek", "Schmetterling", "Finger"):
            a = self.run_word(w)
            self.assertEqual(len(a["de"]["morphemes"]), 1, w)
            self.assertTrue(all(not t["found"] for t in a["targets"]), w)

    def test_derived_word_is_not_treated_as_simplex(self):
        # Gesundheit = gesund + -heit : 쪼갤 수 있으므로 계속 진행(→ 번역기 호출을 시도한다)
        with self.assertRaises(AssertionError):
            self.run_word("Gesundheit")


class WordSplitTests(unittest.TestCase):
    """단어 분리 규칙(compound.py): 합성어 경계에서만 나누고 경계는 철자로 확인한다. 번역기 호출 없음."""

    def split(self, word):
        from compound import split_word

        return split_word(word)

    def test_compound_is_split_only_at_compound_boundaries(self):
        # 접사를 떼지 않는다: Schreiber 는 schreib + -er 가 아니라 한 요소
        s = self.split("Kugelschreiber")
        self.assertEqual((s.status, [u.text for u in s.units], s.links), ("compound", ["Kugel", "Schreiber"], []))
        self.assertTrue(all(len(u.morphemes) == 1 and u.morphemes[0].role == "root" for u in s.units))

    def test_links_come_from_the_spelling(self):
        s = self.split("Abfahrtszeit")
        self.assertEqual(([u.text for u in s.units], s.links), (["Abfahrt", "Zeit"], ["s"]))

    def test_part_text_comes_from_the_spelling_not_the_analyzer_name(self):
        # decompose_de 는 접두사를 붙여 'VerTeiler' 로 부르지만 요소의 글자는 입력 철자
        self.assertEqual([u.text for u in self.split("Hauptverteiler").units], ["Haupt", "Verteiler"])

    def test_single_root_part_keeps_the_analyzer_lemma(self):
        s = self.split("Krankenhaus")
        self.assertEqual(len(s.units), 2)
        self.assertEqual(s.units[0].morphemes[0].lemma.lower(), "krank")

    def test_derived_word_keeps_its_affixes(self):
        # 합성어 경계가 없는 파생어는 건드리지 않는다 (접사를 그대로 떼어 비교한다)
        s = self.split("Gesundheit")
        self.assertEqual(s.status, "single")
        self.assertTrue(any(m.role == "suffix" for u in s.units for m in u.morphemes))

    def test_simplex_is_one_block(self):
        s = self.split("Haus")
        self.assertEqual((s.status, len(s.units), len(s.units[0].morphemes)), ("single", 1, 1))

    def test_misaligned_analyzer_output_is_not_trusted(self):
        # 분해기가 'Schreibe' 로 잘못 자르면 쪼개지 않고, 원래 요소는 analyzer_units 로 남긴다
        s = self.split("Liebesbriefschreiber")
        self.assertEqual((s.status, [u.text for u in s.units], s.links), ("unverified", ["Liebesbriefschreiber"], []))
        self.assertEqual([u.text for u in s.analyzer_units], ["Liebe", "Brief", "Schreibe"])

    def test_unverified_word_stops_before_the_translator(self):
        from pipeline import analyze

        class Exploding:
            def lookup(self, *a, **k):
                raise AssertionError("번역기를 부르면 안 된다")

            lookup_pos = lookup

        a = analyze("Liebesbriefschreiber", Exploding())
        self.assertTrue(a["isGermanWord"])
        self.assertEqual(len(a["de"]["morphemes"]), 1)
        self.assertEqual([t["lang"] for t in a["targets"]], ["en", "ko"])  # 일본어는 결과에서 뺐다


class MorphoLexEnglishTests(unittest.TestCase):
    """상성 분석기의 영어 분해(MorphoLex-en 우선). 인덱스(tree_en/tree_en.sqlite)가 없으면 건너뛴다."""

    @classmethod
    def setUpClass(cls):
        from morpholex import segm_of

        if segm_of("transportation") is None:
            raise unittest.SkipTest("tree_en/tree_en.sqlite 없음 (python tree_en/build_en_index.py)")

    def parts(self, text):
        from targets import decompose_en

        return [[(m.surface, m.role) for m in u.morphemes] for u in decompose_en(text)]

    def test_latin_roots_come_from_morpholex(self):
        self.assertEqual(self.parts("transportation"), [[("trans", "prefix"), ("port", "root"), ("-ion", "suffix")]])
        self.assertEqual(self.parts("import"), [[("in", "prefix"), ("port", "root")]])  # 원형으로 맞춘 어근

    def test_compound_braces_become_separate_units(self):
        self.assertEqual([[s for s, _ in u] for u in self.parts("rainbow")], [["rain"], ["bow"]])

    def test_simplex_stays_whole_and_unknown_words_use_rules(self):
        self.assertEqual(self.parts("hospital"), [[("hospital", "root")]])
        from targets import decompose_en, decompose_en_rules

        w = "zzyzxword"
        self.assertEqual([u.text for u in decompose_en(w)], [u.text for u in decompose_en_rules(w)])
