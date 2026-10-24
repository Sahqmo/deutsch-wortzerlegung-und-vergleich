"""M3 테스트: cd tree && ..\\nlp\\.venv\\Scripts\\python -m unittest test_lookup

입력 처리(정규화·분해)는 분석기만 있으면 돈다. 가지 선별 로직은 작은 가짜 DB 로, 실제 입력은 진짜 인덱스(tree.sqlite)가 있을 때만 돈다.
"""

import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from fastapi import HTTPException  # noqa: E402

import tree_lookup as L  # noqa: E402
import tree_server  # noqa: E402

REAL_DB = L.DB


class NormalizeTests(unittest.TestCase):
    def test_noun_spelling(self):
        for raw in ["regenschirm", "REGENSCHIRM", "  RegenSchirm ", "Regenschirm"]:
            self.assertEqual(L.normalize(raw), "Regenschirm", raw)
        self.assertEqual(L.normalize("fußball"), "Fußball")
        self.assertEqual(L.normalize("ÄPFEL"), "Äpfel")

    def test_only_one_word_of_letters(self):
        for bad in ["", " ", "a", "Regen Schirm", "Regen-Schirm", "Regen1", "x" * 51, "日本語", "e-Mail"]:
            with self.assertRaises(L.InputError, msg=repr(bad)):
                L.normalize(bad)


class SplitTests(unittest.TestCase):
    def split(self, word):
        return L.split_input(L.normalize(word))

    def test_simplex_is_not_split(self):
        s = self.split("Regen")
        self.assertEqual((s.status, s.parts, s.links), ("single", ["Regen"], []))

    def test_compound_boundaries_and_links(self):
        s = self.split("Regenschirm")
        self.assertEqual((s.status, s.parts, s.links), ("compound", ["Regen", "Schirm"], [""]))
        s = self.split("Sonnenschirm")
        self.assertEqual((s.parts, s.links), (["Sonne", "Schirm"], ["n"]))
        self.assertEqual(self.split("Abfahrtszeit").links, ["s"])

    def test_each_boundary_gets_its_own_link(self):
        # decompose_de 의 평평한 목록은 ['s'] 뿐이라 어느 경계의 것인지 알 수 없다 → 경계마다 정해진다
        self.assertEqual(self.split("Versicherungspflichtgrenze").links, ["s", ""])
        # decompose_de 는 ['en', 's'] 로 순서를 뒤바꿔 준다
        self.assertEqual(self.split("Arbeitslosenversicherung").links, ["s", "en"])

    def test_three_elements(self):
        s = self.split("Regenschirmständer")
        self.assertEqual((s.parts, s.links), (["Regen", "Schirm", "Ständer"], ["", ""]))

    def test_card_text_comes_from_the_spelling(self):
        # decompose_de 가 접두사를 붙여 만드는 'VerTeiler' 가 아니라 입력 철자 그대로
        self.assertEqual(self.split("Hauptverteiler").parts, ["Haupt", "Verteiler"])

    def test_misaligned_analyzer_output_is_not_trusted(self):
        s = self.split("Liebesbriefschreiber")  # 분석기가 'Schreibe' 로 잘못 자른다
        self.assertEqual((s.status, s.parts, s.links), ("unverified", ["Liebesbriefschreiber"], []))
        self.assertEqual(s.analyzer_parts, ["Liebe", "Brief", "Schreibe"])

    def test_element_keys(self):
        self.assertEqual(L.element_keys("Schirme"), ["schirm", "schirme"])  # 기본형이 먼저
        self.assertEqual(L.element_keys("Regen"), ["regen"])
        self.assertEqual(L.element_keys("arbeit"), ["arbeit"])  # 소문자 요소는 표면형만(동사 기본형 arbeiten 으로 새지 않게)


def fake_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        create table node(key text primary key, display text, zipf real, noun integer, source text);
        create table edge(parent text, side text, child text, part text, link text, via text, source text);
        """
    )
    nodes = [
        ("regenbogen", "Regenbogen", 3.7, 1, "wiktionary"),
        ("regenschirm", "Regenschirm", 3.4, 1, "wiktionary"),
        ("regenschirmständer", "Regenschirmständer", 1.2, 1, "corpus"),
        ("regenwald", "Regenwald", 3.4, 1, "corpus"),  # regenschirm 과 같은 빈도, 사전 출처가 먼저
        ("regenklar", "regenklar", 2.0, 0, "wiktionary"),  # 소문자 표제어(형용사)
        ("regenhaut", "Regenhaut", 0.0, 1, "wiktionary"),  # 코퍼스에 없는 사전 합성어
        ("fallschirm", "Fallschirm", 3.3, 1, "wiktionary"),
    ]
    con.executemany("insert into node values (?,?,?,?,?)", nodes)
    edges = [
        ("regen", "head", "regenbogen", "Bogen", "", "lemma", "wiktionary"),
        ("regen", "head", "regenschirm", "Schirm", "", "lemma", "wiktionary"),
        ("regen", "head", "regenwald", "Wald", "", "lemma", "corpus"),
        ("regen", "head", "regenklar", "klar", "", "lemma", "wiktionary"),
        ("regen", "head", "regenhaut", "Haut", "", "lemma", "wiktionary"),
        ("regenschirm", "head", "regenschirmständer", "Ständer", "", "lemma", "corpus"),
        # fall(표면형)/fallen(기본형) 둘 다 fallschirm 을 가리킨다
        ("fall", "head", "fallschirm", "Schirm", "", "surface", "wiktionary"),
        ("fallen", "head", "fallschirm", "Schirm", "", "lemma", "wiktionary"),
    ]
    con.executemany("insert into edge values (?,?,?,?,?,?,?)", edges)
    return con


class BranchesTests(unittest.TestCase):
    def setUp(self):
        self.con = fake_db()

    def names(self, result):
        return [i["key"] for i in result["items"]]

    def test_ranked_by_frequency_then_dictionary_first(self):
        r = L.branches(self.con, ["regen"], "head", noun_only=True)
        self.assertEqual(self.names(r), ["regenbogen", "regenschirm", "regenwald", "regenhaut"])  # regenklar 는 명사가 아니라 빠진다
        self.assertEqual(r["total"], 4)

    def test_noun_filter_can_be_turned_off(self):
        r = L.branches(self.con, ["regen"], "head", noun_only=False)
        self.assertIn("regenklar", self.names(r))

    def test_min_zipf_cuts_rare_words(self):
        r = L.branches(self.con, ["regen"], "head", min_zipf=3.0)
        self.assertEqual(self.names(r), ["regenbogen", "regenschirm", "regenwald"])

    def test_limit_and_offset_page_through_the_same_order(self):
        first = L.branches(self.con, ["regen"], "head", limit=2)
        second = L.branches(self.con, ["regen"], "head", limit=2, offset=2)
        self.assertEqual((first["total"], second["total"]), (4, 4))  # total 은 쪽과 무관
        self.assertEqual(self.names(first) + self.names(second), ["regenbogen", "regenschirm", "regenwald", "regenhaut"])

    def test_same_compound_via_two_keys_appears_once_preferring_lemma(self):
        r = L.branches(self.con, ["fall", "fallen"], "head")
        self.assertEqual(self.names(r), ["fallschirm"])
        self.assertEqual(r["items"][0]["via"], "lemma")
        self.assertEqual(L.branches(self.con, ["fall"], "head")["items"][0]["via"], "surface")

    def test_more_counts_tell_whether_a_card_can_be_expanded(self):
        items = {i["key"]: i for i in L.branches(self.con, ["regen"], "head")["items"]}
        self.assertEqual(items["regenschirm"]["more"], {"head": 1, "tail": 0})
        self.assertEqual(items["regenbogen"]["more"], {"head": 0, "tail": 0})

    def test_empty_when_nothing_matches(self):
        self.assertEqual(L.branches(self.con, ["nichts"], "tail"), {"total": 0, "offset": 0, "items": []})

    def test_present_keys_drops_invented_lemmas(self):
        self.assertEqual(L.present_keys(self.con, ["regen", "regens"]), ["regen"])
        self.assertEqual(L.present_keys(self.con, ["liebesbriefschreibe", "liebesbriefschreiber"]), ["liebesbriefschreiber"])
        self.assertEqual(L.present_keys(self.con, ["fallen", "fall"]), ["fallen", "fall"])


@unittest.skipUnless(REAL_DB.exists(), "tree.sqlite 가 없다 (python tree/build_index.py 로 만든다)")
class TreeTests(unittest.TestCase):
    def test_single_word_has_both_sides(self):
        r = L.tree("Regen", limit=50)
        self.assertEqual((r["word"], r["wordKey"], r["status"], r["links"]), ("Regen", "regen", "single", []))
        (e,) = r["elements"]
        heads = {i["key"]: i for i in e["head"]["items"]}
        tails = {i["key"] for i in e["tail"]["items"]}
        for k in ["regenschirm", "regenbogen", "regenwald"]:
            self.assertIn(k, heads)
        self.assertEqual((heads["regenschirm"]["part"], heads["regenschirm"]["link"]), ("Schirm", ""))
        self.assertIn("dauerregen", tails)  # 왼쪽 가지: Dauer-regen
        self.assertTrue(e["known"])

    def test_branches_are_ordered_by_frequency(self):
        zipfs = [i["zipf"] for i in L.tree("Regen", limit=50)["elements"][0]["head"]["items"]]
        self.assertEqual(zipfs, sorted(zipfs, reverse=True))

    def test_inflected_input_finds_the_lemma(self):
        e = L.tree("Schirme")["elements"][0]
        self.assertEqual(e["keys"], ["schirm"])  # 'schirme' 는 인덱스에 없어 빠진다
        self.assertIn("regenschirm", [i["key"] for i in L.tree("Schirme", limit=50)["elements"][0]["tail"]["items"]])

    def test_compound_input_gets_branches_per_element(self):
        r = L.tree("Sonnenschirm")
        self.assertEqual((r["status"], r["links"]), ("compound", ["n"]))
        sonne, schirm = r["elements"]
        self.assertEqual((sonne["text"], schirm["text"]), ("Sonne", "Schirm"))
        self.assertIn("sonnenschein", [i["key"] for i in sonne["head"]["items"]])
        self.assertEqual({i["link"] for i in sonne["head"]["items"] if i["key"] == "sonnenschein"}, {"n"})  # 가지선 위 -n- 카드
        self.assertIn("bildschirm", [i["key"] for i in schirm["tail"]["items"]])

    def test_three_elements_three_branch_sets(self):
        r = L.tree("Regenschirmständer")
        self.assertEqual([e["text"] for e in r["elements"]], ["Regen", "Schirm", "Ständer"])
        self.assertEqual(len(r["links"]), 2)

    def test_unverified_split_falls_back_to_the_whole_word(self):
        r = L.tree("Liebesbriefschreiber")
        self.assertEqual((r["status"], r["analyzerParts"]), ("unverified", ["Liebe", "Brief", "Schreibe"]))
        (e,) = r["elements"]
        self.assertEqual((e["text"], e["key"], e["known"]), ("Liebesbriefschreiber", "liebesbriefschreiber", False))

    def test_unknown_word_is_not_an_error(self):
        e = L.tree("Asdfgh")["elements"][0]
        self.assertEqual((e["known"], e["head"]["total"], e["tail"]["total"]), (False, 0, 0))

    def test_limit_applies_per_side_per_element(self):
        for e in L.tree("Wasserhaus", limit=7)["elements"]:
            self.assertLessEqual(len(e["head"]["items"]), 7)
            self.assertLessEqual(len(e["tail"]["items"]), 7)
        self.assertGreater(L.tree("Wasserhaus", limit=7)["elements"][0]["head"]["total"], 7)  # 전체 개수는 따로 알려 준다

    def test_depth_by_repeating_branches(self):
        # Regen → Regenschirm → Regenschirmständer: 카드의 key 로 다시 조회한다
        r1 = L.branches_of("regen", "head", limit=100)
        self.assertIn("regenschirm", [i["key"] for i in r1["items"]])
        r2 = L.branches_of("regenschirm", "head")
        self.assertIn("regenschirmständer", [i["key"] for i in r2["items"]])
        self.assertEqual(r2["side"], "head")

    def test_branches_of_validates_arguments(self):
        with self.assertRaises(L.InputError):
            L.branches_of("regen", "left")
        with self.assertRaises(L.InputError):
            L.branches_of("re gen", "head")
        with self.assertRaises(L.InputError):
            L.branches_of("kind", "head", also=("kinder", "re gen"))
        with self.assertRaises(L.InputError):
            L.branches_of("kind", "head", also=("a", "b", "c", "d"))

    def test_also_continues_the_same_list_as_the_first_page(self):
        # Krankenhaus 의 Krank 는 키가 둘(kranke, krank)이라 /tree 의 첫 쪽은 둘을 합친 목록이다. '더 보기'도 같은 키들로 불러야 이어진다
        krank = L.tree("Krankenhaus", limit=5)["elements"][0]
        self.assertEqual(krank["keys"], ["kranke", "krank"])
        first = krank["head"]
        rest = L.branches_of(krank["key"], "head", also=tuple(krank["keys"][1:]), limit=100, offset=5)
        self.assertEqual(rest["total"], first["total"])  # 같은 목록
        whole = L.branches_of(krank["key"], "head", also=tuple(krank["keys"][1:]), limit=100)
        self.assertEqual([i["key"] for i in first["items"] + rest["items"]], [i["key"] for i in whole["items"]])
        alone = L.branches_of(krank["key"], "head", limit=100)  # 첫 키만으로는 다른 목록이 된다
        self.assertNotEqual(alone["total"], first["total"])

    def test_health(self):
        h = L.health()
        self.assertTrue(h["index"])
        self.assertGreater(h["nodes"], 100_000)


class ServerTests(unittest.TestCase):
    """라우트 함수를 직접 부른다(TestClient 에 필요한 httpx 가 설치돼 있지 않다). 실제 HTTP 는 서버를 띄워 따로 확인한다."""

    def test_bad_input_is_422(self):
        with self.assertRaises(HTTPException) as cm:
            tree_server.tree("Regen Schirm", 30, True, 0.0)
        self.assertEqual(cm.exception.status_code, 422)
        with self.assertRaises(HTTPException) as cm:
            tree_server.branches("re gen", "head", 30, 0, True, 0.0, "")
        self.assertEqual(cm.exception.status_code, 422)
        with self.assertRaises(HTTPException) as cm:
            tree_server.branches("kind", "head", 30, 0, True, 0.0, "kinder,k nd")
        self.assertEqual(cm.exception.status_code, 422)

    def test_branches_route_passes_also_through(self):
        r = tree_server.branches("krank", "head", 5, 0, True, 0.0, "kranke")
        self.assertEqual(r["total"], L.tree("Krankenhaus", limit=1)["elements"][0]["head"]["total"])

    def test_missing_index_is_503_with_instructions(self):
        with mock.patch.object(L, "DB", HERE / "gibt-es-nicht.sqlite"):
            with self.assertRaises(HTTPException) as cm:
                tree_server.tree("Regen", 30, True, 0.0)
            self.assertEqual(cm.exception.status_code, 503)
            self.assertIn("build_index.py", cm.exception.detail)
            self.assertEqual(tree_server.health(), {"ok": True, "index": False})  # 서비스 자체는 살아 있다


if __name__ == "__main__":
    unittest.main()
