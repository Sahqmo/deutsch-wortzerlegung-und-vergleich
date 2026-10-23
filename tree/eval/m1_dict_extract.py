"""M1: 형태소 사전(german-morph-dictionaries 의 DE_morph_dict.txt, CC-BY-SA-4.0)에서 필요한 부분만 뽑는다.

사전 형식: 단어 형태가 한 줄, 그 아래에 '기본형 품사,속성' 줄이 이어진다.
  gegangen
  gehen V,ppast
받아 온 파일은 신뢰할 수 없는 데이터로 보고 python -I 로 읽는다.

사용: python -I tree/eval/m1_dict_extract.py <morf_dict.zip> <m1_pool.csv> <출력 폴더>
출력: forms.json (후보 형태 → 분석 목록), noun_lemmas.txt (보통명사 NN 기본형), proper_lemmas.txt (고유명사 NNP 기본형), tags.json (품사 태그 빈도)
"""
import csv
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path


def main(zip_path: str, pool_csv: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    want: set[str] = set()
    for r in csv.DictReader(open(pool_csv, encoding="utf-8")):
        f = r["form"]
        want.update({f, f[:1].upper() + f[1:]})
    forms: dict[str, list[list[str]]] = {}
    noun_lemmas: set[str] = set()
    proper_lemmas: set[str] = set()
    tags: Counter[str] = Counter()
    z = zipfile.ZipFile(zip_path)
    with z.open(z.namelist()[0]) as fh:
        current = ""
        for raw in fh:
            line = raw.decode("utf-8", "replace").rstrip("\n")
            if " " not in line:
                current = line
                continue
            lemma, tag = line.split(" ", 1)
            category = tag.split(",", 1)[0]
            tags[category] += 1
            if category == "NN":
                noun_lemmas.add(lemma)
            elif category == "NNP":
                proper_lemmas.add(lemma)
            if current in want:
                forms.setdefault(current, []).append([lemma, tag])
    (out / "forms.json").write_text(json.dumps(forms, ensure_ascii=False), encoding="utf-8")
    (out / "noun_lemmas.txt").write_text("\n".join(sorted(noun_lemmas)), encoding="utf-8")
    (out / "proper_lemmas.txt").write_text("\n".join(sorted(proper_lemmas)), encoding="utf-8")
    (out / "tags.json").write_text(json.dumps(tags.most_common(), ensure_ascii=False), encoding="utf-8")
    print("forms:", len(forms), "| noun lemmas:", len(noun_lemmas), "| proper:", len(proper_lemmas), "| tags:", tags.most_common(8))


if __name__ == "__main__":
    main(*sys.argv[1:4])
