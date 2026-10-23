"""M2 테스트: python -m unittest tree.test_index  (저장소 루트에서) 또는 cd tree && ..\\nlp\\.venv\\Scripts\\python -m unittest test_index

순수 함수(경계 찾기·이분 나누기·빈도 변환)는 항상 돌고, 실제 인덱스(tree.sqlite)가 있을 때만 통합 테스트가 돈다.
"""

import sqlite3
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_index import (  # noqa: E402
    DUMP,
    binarize,
    boundary_links,
    boundary_walk,
    foreign,
    join_parts,
    noun_compound,
    same_last,
    same_part,
    zipf_from_prop,
)

DB = HERE / "tree.sqlite"


class BoundaryTests(unittest.TestCase):
    def test_links_between_parts(self):
        self.assertEqual(boundary_links("Regenschirm", ["Regen", "Schirm"]), [""])
        self.assertEqual(boundary_links("Abfahrtszeit", ["Abfahrt", "Zeit"]), ["s"])
        self.assertEqual(boundary_links("Sonnenschirm", ["Sonne", "Schirm"]), ["n"])
        self.assertEqual(boundary_links("Gänsefeder", ["Gäns", "Feder"]), ["e"])

    def test_three_parts_get_a_link_per_boundary(self):
        # 경계 하나에만 연결요소가 있어도 어느 경계의 것인지 단어 철자로 정해진다
        self.assertEqual(boundary_links("Versicherungspflichtgrenze", ["Versicherung", "Pflicht", "Grenze"]), ["s", ""])
        self.assertEqual(boundary_links("Bundesausbildungsförderungsgesetz", ["Bund", "Ausbildung", "Förderungsgesetz"]), ["es", "s"])

    def test_walk_gives_positions_in_the_word(self):
        # 카드에 보일 글자를 단어 철자에서 직접 자르기 위한 위치
        self.assertEqual(boundary_walk("Abfahrtszeit", ["Abfahrt", "Zeit"]), (["s"], [(0, 7), (8, 12)]))
        links, spans = boundary_walk("Hauptverteiler", ["Haupt", "Ver", "Teiler"])
        self.assertEqual("Hauptverteiler"[spans[1][0] : spans[2][1]], "verteiler")  # 'VerTeiler' 가 아니라 단어 그대로

    def test_misaligned_rows_are_rejected(self):
        self.assertIsNone(boundary_links("Regenschirm", ["Regen", "Bogen"]))
        self.assertIsNone(boundary_links("Regenschirmx", ["Regen", "Schirm"]))  # 끝이 남는다
        self.assertIsNone(boundary_links("Regenschirm", ["Regen", ""]))

    def test_join_parts(self):
        self.assertEqual(join_parts(["Abfahrt", "Zeit"], ["s"]), "Abfahrtszeit")
        self.assertEqual(join_parts(["Regen", "Schirm", "Ständer"], ["", ""]), "Regenschirmständer")


class BinarizeTests(unittest.TestCase):
    known = staticmethod(lambda text: {"regenschirm": 3.3, "ständer": 2.5, "schirmständer": 0.0, "regen": 4.0}.get(text.lower(), 0.0))

    def test_prefers_the_split_whose_parts_are_known(self):
        k, score = binarize(["Regen", "Schirm", "Ständer"], ["", ""], self.known)
        self.assertEqual(k, 2)  # (Regenschirm) + Ständer
        self.assertAlmostEqual(score, 2.5)

    def test_ties_go_to_left_branching(self):
        k, _ = binarize(["A", "B", "C"], ["", ""], lambda t: 1.0)
        self.assertEqual(k, 2)


class SmallHelpersTests(unittest.TestCase):
    def test_same_part(self):
        self.assertTrue(same_part("Sauger", "saug"))
        self.assertTrue(same_part("Schirm", "schirm"))
        self.assertFalse(same_part("Regen", "Schirm"))
        self.assertFalse(same_part("Ab", "Abfahrt"))  # 너무 짧은 것은 인정하지 않는다

    def test_same_last_allows_different_granularity(self):
        self.assertTrue(same_last("Nehmer", "teilnehmer"))  # decompose_de: Teil|Nehmer, HanTa: teilnehmer
        self.assertTrue(same_last("Sauger", "saug"))
        self.assertFalse(same_last("Ab", "Abfahrt"))
        self.assertFalse(same_last("Regen", "Schirm"))

    def test_foreign_words(self):
        self.assertTrue(foreign("Generating"))  # 영어 단어
        for german in ["Kindergarten", "Software", "Handy", "Regenschirm"]:
            self.assertFalse(foreign(german), german)

    def test_zipf_from_prop(self):
        self.assertEqual(zipf_from_prop(1e-6), 3.0)  # 10억 단어당 1000번
        self.assertEqual(zipf_from_prop(0), 0.0)


@unittest.skipUnless(DUMP.exists(), "Wiktionary 덤프(nlp/data/de.parquet)가 없다")
class NounCompoundTests(unittest.TestCase):
    def test_homograph_endings_are_nouns(self):
        # 대문자로 써도 HanTa 가 동사로 찍는 말(Sucht)이 Wiktionary 에 명사로 있으면 명사 합성어다
        for last in ["Sucht", "Zeuge", "Weise", "Haut", "Verbot"]:
            self.assertTrue(noun_compound(last), last)

    def test_adjective_ending_is_not_a_noun_compound(self):
        self.assertFalse(noun_compound("klar"))  # sonnenklar

    def test_unknown_rare_ending_is_not_judged(self):
        self.assertTrue(noun_compound("Sauger"))  # Wiktionary 에도 없고 드물어서 HanTa 꼬리표를 믿지 않는다


@unittest.skipUnless(DB.exists(), "tree.sqlite 가 없다 (python tree/build_index.py 로 만든다)")
class IndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)

    def kids(self, parent, side):
        rows = self.con.execute(
            "select e.child, e.part, e.link, e.via from edge e where e.parent = ? and e.side = ?", (parent, side)
        ).fetchall()
        return {c: (part, link, via) for c, part, link, via in rows}

    def test_regen_head_and_schirm_tail(self):
        head = self.kids("regen", "head")
        for word in ["regenschirm", "regenbogen", "regenwald"]:
            self.assertIn(word, head)
        self.assertEqual(head["regenschirm"], ("Schirm", "", "lemma"))
        tail = self.kids("schirm", "tail")
        self.assertEqual(tail["regenschirm"][0], "Regen")
        self.assertIn("bildschirm", tail)

    def test_linking_element_is_kept(self):
        self.assertEqual(self.kids("sonne", "head")["sonnenschirm"][1], "n")  # Sonne-n-Schirm
        self.assertEqual(self.kids("abfahrt", "head")["abfahrtszeit"][1], "s")

    def test_surface_and_lemma_both_find_the_compound(self):
        # Fallschirm = fallen + Schirm: 표면형 Fall 로도, 기본형 fallen 으로도 찾는다
        self.assertEqual(self.kids("fall", "head")["fallschirm"][2], "surface")
        self.assertEqual(self.kids("fallen", "head")["fallschirm"][2], "lemma")

    def test_depth_chain(self):
        self.assertIn("regenschirmständer", self.kids("regenschirm", "head"))

    def test_non_compounds_do_not_appear(self):
        head = self.kids("regen", "head")
        for word in ["regensburg", "regent", "regeneration", "regentin", "regentschaft"]:
            self.assertNotIn(word, head)

    def test_frequency_orders_branches(self):
        z = dict(self.con.execute("select key, zipf from node where key in ('regenbogen','regenschirm','regenschirmständer')").fetchall())
        self.assertGreater(z["regenbogen"], z["regenschirm"])
        self.assertGreater(z["regenschirm"], z.get("regenschirmständer", 0.0))


if __name__ == "__main__":
    unittest.main()
