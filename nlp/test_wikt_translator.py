"""wikt_translator 테스트. 인터넷도 실제 de.parquet 도 쓰지 않는다(작은 가짜 parquet 을 임시 폴더에 만든다).
실행: cd nlp && .venv\Scripts\python -m unittest test_wikt_translator
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from wikt_translator import WiktFirstTranslator, build_index, clean, sense_no

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
except ImportError:  # pragma: no cover
    pa = pq = None


def _t(lang: str, word: str, sense: str = "1") -> dict:
    return {"lang_code": lang, "lang": lang, "word": word, "sense_index": sense, "roman": ""}


class FakeBase:
    """번역기 대역: 부른 내역을 적고 'GTX-<dst>' 를 돌려준다."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def lookup(self, text: str, src: str, dst: str) -> list[str]:
        self.calls.append((text, src, dst))
        return [f"GTX-{dst}"]

    def lookup_pos(self, text: str, src: str, dst: str) -> dict[str, list[str]]:
        self.calls.append((text, src, dst))
        return {"noun": [f"GTX-{dst}"]}


class CleanTests(unittest.TestCase):
    def test_parentheses_and_commas(self):
        self.assertEqual(clean("umbrella , (ugs, England) brolly"), ["umbrella", "brolly"])

    def test_semicolon_dedupe_and_blank(self):
        self.assertEqual(clean("a; A ; b,, "), ["a", "b"])

    def test_empty(self):
        self.assertEqual(clean(None), [])
        self.assertEqual(clean("(nur Hinweis)"), [])

    def test_sense_no(self):
        self.assertEqual(sense_no("2"), 2)
        self.assertEqual(sense_no("1, 2"), 1)
        self.assertEqual(sense_no("1a"), 1)
        self.assertEqual(sense_no(None), 999)


@unittest.skipIf(pq is None, "pyarrow 가 없다")
class LookupMainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        d = Path(cls._tmp.name)
        cls.parquet = d / "de.parquet"
        cls.index = d / "wt.sqlite"
        rows = {
            "word": ["Handschuh", "Krankenhaus", "Fernweh", "Regenschirm", "Bank"],
            "translations": [
                [_t("ko", "장갑"), _t("en", "glove"), _t("fr", "gant")],  # 영어·한국어 둘 다
                [_t("en", "hospital"), _t("en", "infirmary", "2")],  # 영어만 (한국어 없음)
                [_t("ko", "향수병", "1")],  # 한국어만 (영어 없음)
                [_t("en", "umbrella , (ugs, England) brolly")],
                [_t("en", "bank", "2"), _t("en", "bench", "1")],  # 뜻 번호 순
            ],
        }
        pq.write_table(pa.table(rows), cls.parquet)
        cls.ok = build_index(cls.parquet, cls.index)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        self.base = FakeBase()
        self.tr = WiktFirstTranslator(self.base, self.parquet, self.index)

    def tearDown(self):
        if self.tr._db is not None:
            self.tr._db.close()

    def test_index_built(self):
        self.assertTrue(self.ok)
        self.assertTrue(self.tr.enabled)

    def test_both_languages_from_wiktionary(self):
        self.assertEqual(self.tr.lookup_main("Handschuh", "ko"), ["장갑"])
        self.assertEqual(self.tr.lookup_main("Handschuh", "en"), ["glove"])
        self.assertEqual(self.base.calls, [])  # 번역기는 부르지 않았다

    def test_missing_language_falls_back_per_language(self):
        self.assertEqual(self.tr.lookup_main("Krankenhaus", "en"), ["hospital", "infirmary"])
        self.assertEqual(self.tr.lookup_main("Krankenhaus", "ko"), ["GTX-ko"])  # 한국어만 번역기
        self.assertEqual(self.base.calls, [("Krankenhaus", "de", "ko")])

    def test_korean_only_entry(self):
        self.assertEqual(self.tr.lookup_main("Fernweh", "ko"), ["향수병"])
        self.assertEqual(self.tr.lookup_main("Fernweh", "en"), ["GTX-en"])

    def test_source_is_reported(self):
        self.assertEqual(self.tr.lookup_main_src("Handschuh", "ko"), (["장갑"], "wiktionary"))
        self.assertEqual(self.tr.lookup_main_src("Krankenhaus", "ko"), (["GTX-ko"], "translator"))

    def test_unknown_word_uses_translator(self):
        self.assertEqual(self.tr.lookup_main("Zzzwort", "en"), ["GTX-en"])

    def test_other_target_language_uses_translator(self):
        self.assertEqual(self.tr.lookup_main("Handschuh", "ja"), ["GTX-ja"])

    def test_cleaned_candidates(self):
        self.assertEqual(self.tr.lookup_main("Regenschirm", "en"), ["umbrella", "brolly"])

    def test_sense_order(self):
        self.assertEqual(self.tr.lookup_main("Bank", "en"), ["bench", "bank"])

    def test_case_insensitive_key(self):
        self.assertEqual(self.tr.lookup_main("handschuh", "ko"), ["장갑"])

    def test_component_lookups_still_go_to_translator(self):
        self.assertEqual(self.tr.lookup("Handschuh", "de", "ko"), ["GTX-ko"])
        self.assertEqual(self.tr.lookup_pos("Handschuh", "de", "en"), {"noun": ["GTX-en"]})


class DisabledTests(unittest.TestCase):
    def test_without_data_everything_goes_to_translator(self):
        with tempfile.TemporaryDirectory() as d:
            base = FakeBase()
            tr = WiktFirstTranslator(base, Path(d) / "none.parquet", Path(d) / "none.sqlite")
            self.assertFalse(tr.enabled)
            self.assertEqual(tr.lookup_main("Handschuh", "ko"), ["GTX-ko"])


if __name__ == "__main__":
    unittest.main()
