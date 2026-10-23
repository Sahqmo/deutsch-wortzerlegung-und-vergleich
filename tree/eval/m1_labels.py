"""M1 정답 라벨 (사람이 적은 것 — 이 프로젝트의 작성자가 검토해야 하는 값).

label:  C = 시드가 바로 앞(head)/뒤(tail) 요소인 복합명사(굴절형 포함)
        D = 시드가 들어 있지만 더 깊은 단계의 후손 (Regenbogenfarbe: Regen → Regenbogen → Regenbogenfarbe)
        N = 해당 없음 (지명, 동사, 형용사, 우연한 철자 일치, 파생어)
        ? = 판단이 애매해서 점수에서 제외
lemma:  C/D 의 명사 기본형(단수 1격)

실행: python tree/eval/m1_labels.py  → m1_labels.csv 를 쓰고, m1_pool.csv 의 모든 행에 라벨이 있는지 검사한다.
"""
import csv
from pathlib import Path

HERE = Path(__file__).parent

# (시드, 형태) -> (라벨, 기본형)
L: dict[tuple[str, str], tuple[str, str]] = {}


def add(seed: str, spec: str) -> None:
    """'형태:라벨[:기본형]' 을 공백으로 이은 문자열."""
    for item in spec.split():
        parts = item.split(":")
        form, label = parts[0], parts[1]
        L[(seed, form)] = (label, parts[2] if len(parts) > 2 else "")


add("Regen", """
regensburg:N regenbogen:C:Regenbogen regenwald:C:Regenwald regensburger:N regeneration:N regenschirm:C:Regenschirm
regenwasser:C:Regenwasser regenten:N regenfälle:C:Regenfall regentschaft:N regenzeit:C:Regenzeit regenschauer:C:Regenschauer
regentropfen:C:Regentropfen regenerative:N regenerieren:N regenwetter:C:Regenwetter regenfällen:C:Regenfall regenerativen:N
regenbogens:C:Regenbogen regeneriert:N regentin:N regenwürmer:C:Regenwurm regenjacke:C:Regenjacke regenschirme:C:Regenschirm
regenwälder:C:Regenwald regenwaldes:C:Regenwald regenmantel:C:Regenmantel regenerativer:N regenwolken:C:Regenwolke
regentage:C:Regentag regenstauf:N regenmengen:C:Regenmenge regengüsse:C:Regenguss regenmenge:C:Regenmenge regenwurm:C:Regenwurm
regenbogenfarben:D:Regenbogenfarbe regenerativ:N regenguss:C:Regenguss regenschutz:C:Regenschutz regenrinne:C:Regenrinne
regentag:C:Regentag regentagen:C:Regentag regenbögen:C:Regenbogen regengüssen:C:Regenguss regenwäldern:C:Regenwald
""")
add("Sonne", """
sonnenschein:C:Sonnenschein sonnenuntergang:C:Sonnenuntergang sonnenaufgang:C:Sonnenaufgang sonnenbrille:C:Sonnenbrille
sonnenlicht:C:Sonnenlicht sonnenstrahlen:C:Sonnenstrahl sonnensystem:C:Sonnensystem sonneberg:N sonnenbrand:C:Sonnenbrand
sonnenfinsternis:C:Sonnenfinsternis sonnencreme:C:Sonnencreme sonnenbrillen:C:Sonnenbrille sonnenschutz:C:Sonnenschutz
sonnenblumen:C:Sonnenblume sonneneinstrahlung:C:Sonneneinstrahlung sonnenberg:N sonnensystems:C:Sonnensystem
sonnenenergie:C:Sonnenenergie sonnenschirm:C:Sonnenschirm sonneborn:N sonnenstrahl:C:Sonnenstrahl sonnenblume:C:Sonnenblume
sonnenhof:? sonnenuntergänge:C:Sonnenuntergang sonnenseite:C:Sonnenseite sonnenklar:N sonnenstunden:C:Sonnenstunde
sonnengott:C:Sonnengott sonnenallee:? sonnenuhr:C:Sonnenuhr sonnensegel:C:Sonnensegel sonnenstrahlung:C:Sonnenstrahlung
sonnenbad:C:Sonnenbad sonnenstand:C:Sonnenstand sonnenstich:C:Sonnenstich sonnenschirme:C:Sonnenschirm
sonnenkönig:C:Sonnenkönig sonnenblumenkerne:D:Sonnenblumenkern sonnenbaden:N sonnenflecken:C:Sonnenfleck
sonnenblumenöl:D:Sonnenblumenöl sonnenscheindauer:D:Sonnenscheindauer sonnenstrom:C:Sonnenstrom sonnengottes:C:Sonnengott
sonnentag:C:Sonnentag
""")
add("Schirm", """
bildschirm:C:Bildschirm regenschirm:C:Regenschirm bildschirme:C:Bildschirm fallschirm:C:Fallschirm bildschirmen:C:Bildschirm
sonnenschirm:C:Sonnenschirm regenschirme:C:Regenschirm bildschirms:C:Bildschirm abschirmen:N rettungsschirm:C:Rettungsschirm
sonnenschirme:C:Sonnenschirm abzuschirmen:N flachbildschirm:D:Flachbildschirm gleitschirm:C:Gleitschirm
schutzschirm:C:Schutzschirm lampenschirm:C:Lampenschirm fallschirme:C:Fallschirm flachbildschirme:D:Flachbildschirm
sperrbildschirm:D:Sperrbildschirm regenschirmen:C:Regenschirm sonnenschirmen:C:Sonnenschirm computerbildschirm:D:Computerbildschirm
startbildschirm:D:Startbildschirm fallschirmen:C:Fallschirm lampenschirme:C:Lampenschirm radarschirm:C:Radarschirm
fernsehbildschirm:D:Fernsehbildschirm fernsehschirm:C:Fernsehschirm flachbildschirmen:D:Flachbildschirm hauptbildschirm:D:Hauptbildschirm
ladebildschirm:D:Ladebildschirm wandschirm:C:Wandschirm grossbildschirm:? schutzschirme:C:Schutzschirm
anmeldebildschirm:D:Anmeldebildschirm regenschirms:C:Regenschirm rettungsschirme:C:Rettungsschirm ampelschirm:C:Ampelschirm
fallschirms:C:Fallschirm hauptschirm:C:Hauptschirm gleitschirme:C:Gleitschirm farbbildschirm:D:Farbbildschirm
rettungsschirms:C:Rettungsschirm beschirmen:N radarschirmen:C:Radarschirm
""")


def main() -> None:
    pool = list(csv.DictReader((HERE / "m1_pool.csv").open(encoding="utf-8")))
    missing = [(r["seed"], r["form"]) for r in pool if (r["seed"], r["form"]) not in L]
    extra = [k for k in L if k not in {(r["seed"], r["form"]) for r in pool}]
    assert not missing, f"라벨이 없는 후보: {missing}"
    assert not extra, f"후보에 없는 라벨: {extra}"
    with (HERE / "m1_labels.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "side", "form", "label", "lemma"])
        for r in pool:
            label, lemma = L[(r["seed"], r["form"])]
            w.writerow([r["seed"], r["side"], r["form"], label, lemma])
    counts: dict[str, int] = {}
    for label, _ in L.values():
        counts[label] = counts.get(label, 0) + 1
    print("OK", len(pool), "rows", counts)


if __name__ == "__main__":
    main()
