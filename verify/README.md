# verify — 합성어 판정과 그 평가

메인 화면(`/`)이 독일어 낱말을 쪼개 보고, **그 낱말이 정말 합성어인가**를 판정한다.
먼저 **고유명사**(분석기가 낱말 전체를 이름으로 안다)이거나, 분리·비분리 전철(`ab-` · `ver-` …)이나 접미사(`-ung` · `-heit` …)를 떼고 남은 꼴이 **별도의 단어 한 개**인 **파생어**이면 합성어 경계를 찾기 전에 **합성어 아님**으로 정한다(3단계, 2026-12-07, 사용자가 정한 기준: `rule.derived_reason`). 합성어 사전(Wiktionary 어원)이 합성어로 적어 둔 낱말은 전철·접미사 파생 판정보다 사전을 따른다.
그 밖에는 나눈 요소가 모두 실제 독일어 단어이고 마지막 요소(핵어)가 명사이면 **합성어 맞음**(`ok`)이다.
다만 형태 분석기가 한 덩어리로 읽는 낱말을 글자 통계로만 나눈 분해는 **낱말 전체 검사**도 통과해야 한다(2단계): 3글자 이하인 요소는 다른 합성어 하나 이상에서 쓰인 적이 있어야 한다(`short`). 낱말이 요소들의 평균보다 더 흔하면 한 낱말로 보는 검사(`frequent`)도 만들었지만 흔한 실제 합성어(`Rucksack`)를 막아서 꺼 두었다(`rule.py` 의 `kk = None`).
낱말이 사전(독일어판 Wiktionary)에 실려 있으면 두 가지를 더 본다(6단계, 2026-12-08, `wikt.py`): 어원란이 차용어라고 적은 낱말은 합성어인지 따지지 않고 **외래어**(`loan`. 화면의 별도 판정이고, 평가에서는 ‘합성어 맞음이 아닌 쪽’으로 센다)로 알리고, 나눈 자리가 사전의 음절 경계가 아니면 음절 경계에서 다시 나눠 보고 그래도 통과하는 분해가 없으면 **합성어 아님**(`syllable`)이다. 합성어 사전에 통째로 있는 낱말은 조회하지 않는다.
그렇지 않으면 까닭에 따라 **합성어 아님**(나눴지만 요소가 단어가 아니거나 낱말 전체 검사에 걸림 `bad`: proper · loan · prefix · suffix · element · head · short · syllable, 나눌 자리가 없는 낱말 `none`: simplex · derived) 또는 **확인하지 못함**(`none`: unknown · unverified)이다.
번역·점수 진단은 ‘합성어 맞음’일 때만 한다.
이 폴더에는 판정(화면이 쓰는 것)과, 그 판정이 얼마나 맞는지 재는 평가(confusion matrix)가 함께 있다. 주 지표는 **행렬 B: 입력한 낱말이 정말 합성어인가**이고, 행렬 A · E(나눈 요소가 사전에 있는 단어인가)는 참고다.

- 계획과 결정 이력: `계획.md`
- 평가 결과와 해석: `결과.md`
- `results/` (git 에 올린다. 화면의 평가 패널이 `summary.json` 을 읽는다): `tables.md` 표 원본, `summary.json` 요약, `errors.csv` 틀린 것 전부, `audit_sample.csv` 정답 점검용 표본 100건

## 파일

| 파일 | 하는 일 | 읽는 자원 |
|---|---|---|
| `rule.py` | 판정 규칙(순수 함수)과 문턱값: 요소 검사 `split_ok` + 낱말 전체 검사 `whole_ok` = `word_ok`, 고유명사·파생어 검사 `derived_reason`, 전철·접미사 목록, 이 모두를 합친 `page_ok`, 철자 검사 `typo_reason`(5단계)까지 넣은 `final_ok` | 없음 |
| `forms.py` | 요소의 표면형 → 사전에서 찾아볼 후보 꼴 (Schul → Schule) | 없음 |
| `verdict.py` | 요소마다, 그리고 낱말 전체의 고유명사·파생어 특징(`proper` · `derivation` · `listed`)을 모아 판정한다 (`judge`) | **시스템 쪽만**: 기존 분해기(`nlp/`), HanTa, `nlp/lexicon.sqlite`, wordfreq |
| `verify_server.py` | 판정 서비스 (포트 8003). `run.bat` 이 함께 띄운다 | `verdict.py`, `gold_check.py` |
| `gold_check.py` | 화면의 "정답과 견줘 보면": 입력한 낱말이 평가 낱말 목록에 있으면 실제 합성어인지의 정답을 찾아 행렬 B 의 어느 칸(TP/FP/FN/TN)인지 알려 준다(목록에 없으면 정답을 모른다고 한다). 참고로 요소를 사전 넷에서 찾아본 결과도 준다. 자료가 없으면 이 부분만 건너뛴다 | **정답 쪽만**: `gold.py`, `data/eval_items.jsonl` |
| `gold.py` | 요소가 실제 단어인가의 정답 (행렬 A · E) | **독립 사전만**: 아래 넷 |
| `build_dataset.py` | 평가 낱말 만들기 → `data/eval_items.jsonl`. 낱말의 부류(실제 합성어 · 합성어가 아닌 낱말 · 없는 말)가 행렬 B 의 정답이다 | `gold.py`, CompoundPiece |
| `predict.py` | 평가 낱말마다 페이지의 판정을 덤프 → `data/pred_on.jsonl`, `data/pred_off.jsonl` | `verdict.py` |
| `scan.py` | 나눌 자리 찾기(4단계): 분해기가 나눌 자리를 못 찾은 낱말을 모든 자리·연결요소에서 직접 가르고, 조각이 모두 실제 단어이고 핵어가 명사이면 합성어 후보로 올린다. `verdict.judge` 가 부른다. 설정은 dev 에서만 골랐다(`결과.md` 16절) | `verdict.py`·`rule.py` 와 같은 시스템 쪽 자원(HanTa · 합성어 사전의 구성요소 · wordfreq) |
| `typo.py` | 철자 검사(5단계)의 이웃 찾기: 말뭉치에 없는 낱말에서 글자 하나만 고치면(바꾸기 · 빼기 · 넣기 · 자리 바꾸기) 말뭉치에 있는 낱말이 되는가. 끝 글자 이웃은 따로 세고, 그것이 어미만 다른 꼴(굴절형)인지는 `verdict.py` 가 형태 분석기로 본다 | **wordfreq 만** (정답용 사전도 합성어 사전도 읽지 않는다) |
| `select_whole.py` | 낱말 전체 검사의 조건과 문턱값을 dev 에서 고른다 (행렬 B 의 MCC, 5겹 교차검증). test 는 읽지 않는다 | 덤프, `rule.py` |
| `select_typo.py` | 철자 검사의 문턱 · 적용할 길 · 끝 글자 이웃을 dev 에서 고른다 (행렬 B). test 는 읽지 않는다 | 덤프, `rule.py`, `typo.py` |
| `wikt.py` | 사전 조회(6단계)의 표: 독일어판 Wiktionary 표제어마다 어원란의 차용 표지와 음절 나눔, 격·수 굴절형 → 표제어. 처음 쓸 때 `data/cache/wikt_lookup.json` 을 만든다(직접 돌리면 다시 만든다) | `nlp/data/de.parquet` 의 `etymology_text` · `hyphenation` · `inflection_forms` 만 (정답에 쓰는 `morph_type` 은 읽지 않는다) |
| `select_lookup.py` | 사전 조회의 설정(차용 표지 좁게/넓게, 음절 경계에서 막기/다시 나누기)을 dev 에서 고른다 (행렬 B). test 는 읽지 않는다 | 덤프, `rule.py`, `wikt.py`, `scan.py` |
| `augment_lookup.py` | 5단계 덤프에 사전 조회를 덧붙여 6단계 덤프를 만든다(조회가 판정을 바꿀 수 있는 낱말만 새로 판정). `predict.py` 로 만든 줄과 같음을 대조해 확인했다 | 5단계 덤프, `verdict.py`, `wikt.py` |
| `run_eval.py` | 덤프 × 정답 → confusion matrix · 지표 → `results/`. 낱말 전체 검사를 넣기 전과 뒤도 같은 낱말에서 견준다 | `gold.py`, `rule.py` |
| `make_manual_sample.py` | 사람이 o · x · ? 로 라벨링할 표본 400개를 뽑는다 (`results/manual_sample.csv`, 열쇠는 `manual_sample_key.csv`) | Wiktionary 명사, 합성어 사전, 판정 |
| `score_manual.py` | 사람 라벨(`results/manual_sample_review.csv` + 채점 뒤 수정 `manual_sample_corrections.csv`)로 판정을 채점한다 → `results/manual_eval.md` (읽기용), `results/manual_eval.json` (화면이 읽는다). 시험용 300줄은 규칙을 확정한 뒤 한 번만 | 사람 라벨, 판정 |
| `make_calibration_sample.py` | 큰 자동 평가의 정답을 사람 라벨로 보정하기 위한 두 번째 라벨링 시트를 뽑는다 (`results/calibration_sample.csv`, 열쇠 `calibration_sample_key.csv`) | 평가 낱말 목록, 페이지의 판정 덤프, 사람 라벨 |
| `calibrate.py` | (자동 정답 × 페이지 판정) 네 칸마다 사람이 합성어라 한 비율을 재서 큰 평가의 칸 크기에 곱해, 사람 정답으로 다시 센 confusion matrix 와 95% 구간을 낸다. 칸마다 라벨이 모자라면 보정하지 않는다 | 사람 라벨, 평가 낱말 목록, 판정 덤프 |

판정(`verdict.py`)은 정답용 사전을 읽지 않고, 정답(`gold.py`, `gold_check.py`)은 시스템 자원을 읽지 않는다. 평가가 제 답을 제가 채점하지 않게 하는 경계다.
판정 서비스는 두 쪽을 한 프로세스에서 부르지만(`verify_server.py`), `judge()` 는 `gold_check` 를 부르지 않는다.

## 다시 돌리기 (저장소 루트에서)

```bat
rem 평가에만 필요한 패키지 (판정 서비스는 nlp\requirements.txt 만으로 돈다)
nlp\.venv\Scripts\python.exe -m pip install -r verify\requirements.txt

nlp\.venv\Scripts\python.exe -I -X utf8 verify\build_dataset.py      rem 약 2분
nlp\.venv\Scripts\python.exe -I -X utf8 verify\predict.py on         rem 약 30분 (6단계부터. 낱말 하나에 60ms)
nlp\.venv\Scripts\python.exe -I -X utf8 verify\predict.py off        rem 약 30분 (합성어 사전을 끈 조건)
nlp\.venv\Scripts\python.exe -I -X utf8 verify\run_eval.py dev       rem dev 묶음만: 요소 검사의 문턱값 고르기
nlp\.venv\Scripts\python.exe -I -X utf8 verify\select_whole.py       rem dev 묶음만: 낱말 전체 검사 고르기
nlp\.venv\Scripts\python.exe -I -X utf8 verify\select_typo.py        rem dev 묶음만: 철자 검사 고르기 (5단계 덤프가 있어야 한다)
nlp\.venv\Scripts\python.exe -I -X utf8 verify\select_lookup.py      rem dev 묶음만: 사전 조회 고르기
nlp\.venv\Scripts\python.exe -I -X utf8 verify\run_eval.py           rem test 묶음 → results\
```

`rule.py` 의 문턱값이나 `scan.py` 를 바꿨으면 `predict.py` 부터 다시 돌린다(덤프의 판정과 규칙이 다르면 `run_eval.py` 가 멈춘다). 화면이 읽는 합친 결과까지 갱신하려면 끝에 `score_manual.py` 를 돌린다. 순서: `predict.py on` · `predict.py off`(둘은 동시에 돌려도 된다, 각 30분쯤. 사전 조회만 바꿨으면 `augment_lookup.py` 로 1분쯤: 아래 ‘사전 조회’ 절) → `run_eval.py` → `score_manual.py`.
`-I` 는 내려받은 자료 폴더에서 파이썬 코드가 딸려 들어오지 않게 하는 격리 모드다.
`predict.py` 가 중간에 끊겼으면(메모리 부족 등) `predict.py on resume` · `predict.py off resume` 으로 잇는다: 온전한 줄은 살리고 그 뒤부터 만든다. 판정 코드나 `rule.py` 를 고친 뒤에는 쓰지 않는다. 한 번에 하나씩 돌리면 메모리를 덜 쓴다(하나에 1GB쯤).

## 내려받은 자료 (`data/`, git 에 올리지 않는다)

2026-12-06 에 받았다. 평가와 화면의 "정답과 견줘 보면"에 쓴다. 판정 자체는 이 자료 없이 돈다. 판정 서비스가 시작할 때 이 자료를 백그라운드에서 불러 둔다(약 3초, 메모리 약 370MB).
자료나 `spylls` 가 없는 환경(새로 받은 저장소 등)에서는 "정답과 견줘 보면" 줄만 "하지 못했어요"로 나오고 판정과 나머지는 그대로 돈다. 평가 낱말 목록(`data/eval_items.jsonl`)은 `build_dataset.py` 를 돌리면 다시 생긴다. 되살리려면 아래 출처에서 자료를 받고 `pip install -r verify\requirements.txt`.

| 폴더 | 무엇 | 어디서 | 라이선스 | 크기 |
|---|---|---|---|---|
| `data/compoundpiece/` | CompoundPiece 의 `wiktionary` 묶음 (`train.csv`, `valid.csv`). 영어판 Wiktionary 에서 뽑은 합성어(구성요소 포함)와 비합성어 | Hugging Face `benjamin/compoundpiece` (Minixhofer 외, 2023, arXiv:2305.14214) | MIT (데이터셋 카드 표기). 원자료 Wiktionary 는 CC BY-SA | 전 언어 254,947줄 중 독일어 줄만 쓴다 |
| `data/hunspell-de/` | Hunspell 독일어 철자 사전 `de_DE_frami` (`.aff`, `.dic`) | GitHub `LibreOffice/dictionaries` 의 `de/` | GPL v2 또는 v3, 또는 OASIS 0.1 (`README_extension_owner.txt`). frami 판이 더한 낱말은 "ungeprüft"(검증 안 됨)라고 적혀 있다 | 사전 258,219줄 |
| `data/derivbase/` | DErivBase v2.0 (독일어 파생 가족 사전) 의 표제어 | 슈투트가르트 대학 IMS | CC BY-SA 3.0 | 가족 235,287줄 |
| (기존) `nlp/data/de.parquet` | 독일어판 Wiktionary (kaikki/wiktextract). 표제어와 굴절형만 쓴다 | 이 저장소의 `nlp/build_lexicon.py` 가 받는 것 | CC BY-SA | — |

Hunspell 사전은 순수 파이썬 구현 `spylls` 0.1.7 (MPL-2.0)로 읽는다.

GermaNet 의 합성어 분해 목록은 쓰지 않았다(학술용 약정이 필요하고 이번에는 시간이 없었다). 받게 되면 `gold.py` 에 출처를 하나 더하는 식으로 같은 평가를 다시 돌릴 수 있다.

## 평가를 읽을 때 알아 둘 것

- **주 지표는 행렬 B(입력한 낱말이 정말 합성어인가)다.** 2026-12-06 에 test 를 본 뒤 사용자가 정했다(그 전에는 A 가 주 지표였다). 요소 검사의 문턱값은 dev 에서 A 의 MCC 로 골랐고, 바꾸지 않았다. 같은 날 밤에 더한 낱말 전체 검사(2단계)는 dev 에서 B 의 MCC 로 골랐다(`결과.md` 4절 · 10절).
- 정답은 사람이 하나씩 매긴 것이 아니다. 행렬 B 의 정답은 Wiktionary 의 어원 표기에서 온 평가 낱말의 부류다. 표기가 빠진 실제 합성어가 ‘합성어가 아닌 낱말’에 섞여 있다. 행렬 A · E 의 정답은 사전 넷 중 둘 이상이 받으면 실제 단어, 하나도 안 받으면 아닌 것, 하나만 받으면 불확실(뺌)이다.
- 시스템의 합성어 사전(`nlp/lexicon.sqlite`)은 독일어판 Wiktionary 에서 만든 것이라, 평가 낱말이 그 사전에 통째로 있으면 답을 외운 셈이다. 그래서 **사전에 없는 입력(unseen)** 을 주 지표로 쓴다.
- 문턱값은 dev 묶음(핵어 기준 30%)에서만 정했고, 보고하는 수치는 test 묶음에서 잰 것이다.
- **파생어·고유명사 검사(3단계)는 test 의 틀린 예(`Abtreibung → Abt + Reibung`)를 사용자가 짚은 데서 나왔다.** 전철·접미사 목록과 ‘별도의 단어 한 개’의 정의는 사용자의 기준을 옮긴 것이고 평가 수치를 보고 고르지 않았지만, 합성 동사 보완(`staubsaugen`)과 어형이 변한 꼴을 거르는 보완은 만들면서 연습용 낱말과 시험용 결과의 막힌 낱말을 본 뒤에 넣었다. 그래서 시험용 평가는 이 단계에서 두 번 돌렸다(전체로는 열네 번). 3단계의 수치도 조금 낙관적일 수 있다.
- **test 묶음을 두 번 썼다.** 1단계에서 test 를 본 뒤, 2단계에서 규칙에 낱말 전체 검사를 더하고 같은 test 로 다시 쟀다. 검사의 조건과 문턱값은 dev 에서만 골랐지만, 넣을 검사의 종류는 test 의 틀린 예에서 나온 생각이라 2단계의 수치는 조금 낙관적일 수 있다. 평가 낱말을 dev / test 로 새로 나눠도 이 문제는 풀리지 않는다(이미 본 낱말이 섞일 뿐이다). 깨끗하게 재려면 평가 낱말에 없는 다른 자료가 필요하다(`결과.md` 10절 · 12절).
- 판정은 나눈 자리가 옳은지를 직접 보지 않는다. 낱말 전체 검사(짧은 요소)가 우연히 단어 둘로 나뉘는 비합성어(`Programm → Pro + Gramm`)를 거르지만 절반쯤은 여전히 통과했다(`Zinnober → Zinn + Ober`, `Schokolade → Schoko + Lade`). 요소가 모두 4글자 이상의 실제 단어이면 거를 근거가 없어서, 6단계에서 사전의 어원란 · 음절 나눔을 읽게 했다(이 두 낱말은 이제 ‘합성어 아님’이다. 사전에 표지가 없는 낱말은 여전히 통과한다: 아래 ‘사전 조회’ 절). 낱말 빈도 검사를 다시 켜 보려면 `rule.py` 의 `kk` 를 `0.0` 으로 두고 `predict.py` 부터 다시 돌린다(`결과.md` 4절).
- 행렬 A 는 `Pro + Gramm` 을 ‘요소가 사전에 있는 분해’(정답 양성)로 센다. 그래서 낱말 전체 검사가 이런 분해를 막으면 A 에서는 틀린 것이 된다. A 는 요소 검사가 사전과 얼마나 맞는지 보는 참고 지표다.

## 사람이 라벨링하는 표본 (2026-12-07)

자동 정답(Wiktionary 표기)은 사람이 확인한 것이 아니라서, 사람이 직접 적는 표본을 따로 둔다. `make_manual_sample.py` 가 400개를 뽑는다: 합성어 사전에 없는 Wiktionary 명사를 구분(compound 140 · derivation 130 · simple 130)별로 무작위로 뽑았다(층으로 나눈 이유와 그 한계는 스크립트 머리말).

- `results/manual_sample.csv` — 사람에게 주는 것. 번호 · 낱말 · 판단(o = 합성어 · x = 합성어 아님 · ? = 모르겠음) · 메모. 정답도 페이지의 판정도 빈도도 없다.
- `results/manual_sample_key.csv` — 열쇠. **라벨링이 끝나기 전에는 열어 보지 않는다.** 부분(dev/test) · 구간 · 평가 목록과 겹침 · Wiktionary 구분 · 페이지의 판정이 있다.
- **앞 100줄은 연습용(dev), 뒤 300줄은 시험용(test)이다.** 연습용 라벨은 규칙을 다듬는 데 쓰고(예: 외래어 `Schokolade` 류를 거르는 검사 후보), 시험용은 규칙을 확정한 뒤 한 번만 쓴다. 그러려면 시험용 라벨을 본 뒤에 규칙을 고치지 않아야 한다.
- 표본의 합성어 비율(35%)은 설계한 값이다. 정밀도는 이 비율에 따라 달라지므로, 재현율(사람이 합성어라 한 것 중 찾은 비율)과 특이도(합성어가 아니라 한 것 중 거른 비율)를 층별로 본다.
- 빈도 구간은 드묾 280 · 보통 70 · 흔함 50이다. 합성어 사전에 없는 Wiktionary 명사가 대부분 드문 낱말이라서다. 흔한 낱말에 대한 결론은 50개 위에 서 있다.
- 라벨링 결과(2026-12-07): `results/manual_sample_review.csv` (400줄, 연습용 1줄 빈칸, 시험용 5줄 ?). 채점은 `results/manual_eval.md`.
- 화면의 평가 패널은 이 표본의 시험용 결과를 주 결과로 보여 주고, 자동 정답으로 잰 결과(`results/summary.json`)는 ‘참고’로 접어 둔다. `src/lib/verify-client.ts` 의 `readEvalSummary` 가 `manual_eval.json` 을 읽어 붙인다(없으면 예전 모양 그대로). 라벨을 고치면 `score_manual.py` 를 다시 돌려 JSON 을 새로 만든다 — 평가(`run_eval.py`)는 다시 돌릴 필요가 없다.

## 자동 정답과 사람 라벨을 합치는 방법 (2026-12-08)

화면의 주 결과는 큰 자동 평가(시험용 · 처음 보는 낱말)와 사람 라벨을 한 목록으로 합쳐 센 confusion matrix 이다 (`score_manual.py` 의 `pooled`). 두 목록에 모두 있는 낱말은 사람 라벨이 정답이고, 자동 평가 목록에 없는 사람 라벨 낱말(시험용만)은 더한다. 연습용 라벨은 쓰지 않는다. 일부러 만든 없는 말은 합성어가 아니라고 가정한다.

더 정확하게 하려면 사람 라벨을 더 단다: `make_calibration_sample.py` 가 뽑은 `results/calibration_sample.csv` (239개, FP 칸 전부)에 o / x / ? 를 적어 **`results/calibration_sample_review.csv`** 로 저장하고 `nlp/.venv/Scripts/python -I -X utf8 verify/score_manual.py` 를 다시 돌린다. 이 라벨은 합친 목록에 그대로 들어간다. 칸마다 라벨이 충분하면(`calibrate.py` 의 `MIN_LABELED`) 라벨을 달지 않은 낱말까지 넓혀 본 보정 추정도 `calibrated` 로 붙고, 화면에서는 ‘참고’ 구역으로 나온다. 모자라면 붙지 않고 터미널에 모자란 수가 나온다.

화면에서 다시 점검하기: 평가 패널의 ‘칸별 낱말’에서 낱말을 누르면 새 탭에서 그 낱말의 판정과 칸이 열린다(`/?w=낱말&check=1`, 번역·점수 진단은 건너뜀). 입력한 낱말의 칸은 판정 카드와 패널 제목 줄에 나오고, 정답은 사람 라벨이 먼저, 없으면 자동 정답이다(`gold_check.py`). 모든 낱말의 칸은 `results/pooled_cells.csv` 에 있다 (`score_manual.py` 가 만든다). 판정 서비스는 `--reload` 로 떠 있어서 `gold_check.py` 나 라벨 파일을 고치면 코드 변경은 바로 반영되지만, 라벨 파일만 고쳤을 때는 서비스를 다시 켜야 새 라벨을 읽는다(시작할 때 한 번만 읽는다).

## 화면 설명 줄이기와 발표 자료 (2026-12-08)

화면(`/`)의 설명글을 핵심만 남기고 줄였다. 판정 카드는 배지 · 한 줄 까닭 · 요소와 근거 · 정답과 견준 칸만, 평가 패널은 합친 행렬 · 지표 세 개 · 칸별 낱말 · 참고 접이식만 둔다. 줄이기 전 파일은 `verify/화면-이전판/*.txt` 에 있다(되돌리려면 확장자 `.txt` 를 떼고 `src/app/(main)/game/` 의 같은 이름 파일에 덮는다). 화면에서 뺀 설명(9장 행렬 선택기, 비교 표, 2·3단계 설명, 지표 풀이)은 발표 자료의 쪽과 발표자 노트로 옮겼다.

발표 자료 초안: `verify/발표/합성어_판정_발표_초안.pptx` (22쪽: 본편 16 + 부록 6, 21쪽에 발표자 노트).
- 다시 만들기: `verify/발표/` 에서 `npm i pptxgenjs` 로 설치한 뒤 `node build_deck.js` (설치 위치가 다르면 `NODE_PATH` 를 지정). 같은 폴더의 `apply_theme.js` 가 필요하다.
- 그림은 `verify/발표/img/` 의 화면 캡처(`판정 카드 4종`, `평가 패널`)를 쓴다. 화면이 바뀌면 캡처를 다시 찍어야 한다.
- 수치(합친 결과 재현율 80.7% · 특이도 98.1% · 정밀도 96.2% 등, 6단계 기준)는 `build_deck.js` 안에 직접 적혀 있다. 평가를 다시 돌리면 이 값들을 손으로 고쳐야 한다.

## 나눌 자리 찾기 (4단계, 2026-12-08)

분해기(`nlp/`)가 나눌 자리를 못 찾은 낱말(놓친 합성어의 89%)을 `scan.py` 가 낱말을 가르는 모든 자리와 연결요소에서 시도한다. 조각이 모두 실제 단어이고 마지막 조각이 명사이며, 3글자 이하 조각은 다른 합성어 10개 이상에 쓰였고, 짧은 조각 검사를 통과하면 ‘합성어 맞음’(`route` = `scan`)이다. 찾은 분해는 이름 · 전철 · 접미사 검사를 똑같이 거친다. 설정은 dev 에서만 골랐다.

- 효과(test, 처음 보는 낱말 12,658개): 재현율 60.5% → 81.4%, 정밀도 97.0% → 92.2%, MCC 0.679 → 0.795. 늘어난 잘못 통과 238개 중 175개는 만든 없는 말이다. 자세한 것은 `결과.md` 16절.
- 번역 단계가 쓰는 분해기는 이 낱말을 나누지 못하므로, 화면(`page.tsx`)은 `route === "scan"` 이면 번역·점수 진단을 건너뛰고 판정 결과만 보여 준다.
- `run_eval.py` 의 `page(..., scan=False)` 는 나눌 자리 찾기가 만든 판정을 가려서, 1~3단계 표가 예전 의미를 유지하게 한다. `final_page`(= `scan=True`)가 지금 페이지의 판정이다.

## 철자 검사 (5단계, 2026-12-08)

`Abendsonn` 같은 없는 말(오타)이 ‘합성어 맞음’으로 나오는 것을 막으려고 판정 끝에 넣었다. 기준은 ‘낱말이 말뭉치에 없는데, 글자 하나만 다른 낱말이 말뭉치에 있다’.

- 코드: `typo.py`(이웃 찾기, wordfreq 만 읽는다) · `rule.py` 의 `typo_reason` / `near_hint` / `final_ok` · `verdict.py` 의 `_spelling`. 판정은 `bad` + `reason = "typo"` 이고 화면에서는 ‘확인하지 못함’이다.
- 설정(`rule.py`): `typo_routes = ["scan"]`(나눌 자리 찾기로 나눈 낱말에만), `typo_z = 1.0`(이웃이 말뭉치 목록에 있기만 하면), `typo_tail = True`(끝 글자를 붙이거나 뺀 이웃도 굴절형이 아니면 센다), `hint_z = 2.0`(판정을 바꾸지 않는 안내의 문턱). 앞의 둘은 `select_typo.py` 로 dev 에서 골랐다.
- 효과(test, 처음 보는 낱말 12,658개): 정밀도 92.2% → 95.3%, 재현율 81.4% → 81.0%, MCC 0.795 → 0.817. 통과하는 없는 말 186개 → 48개, 오타로 잘못 본 실제 합성어 21개. 합친 12,913개는 TP 3,904 · FN 929 · FP 199 · TN 7,881.
- 평가용 없는 말은 실제 합성어에서 글자 하나를 바꿔 만든 것이라 이 검사에 유리하다. 없는 말을 거른 비율을 실제 오타의 비율로 읽으면 안 된다.
- 분석기·글자 통계가 스스로 나눈 낱말(`Hausttür`, `Kuchenmesser`)은 판정을 바꾸지 않고 안내만 붙인다.
- 자세한 것은 `결과.md` 17절.

## 사전 조회 (6단계, 2026-12-08)

`Schokolade → Schoko + Lade`, `Zinnober → Zinn + Ober` 처럼 합성어가 아닌데 조각이 모두 단어라서 통과하던 낱말을 거르려고 넣었다. 사전(독일어판 Wiktionary)이 그 낱말에 대해 적어 둔 두 가지를 읽는다.

- 코드: `wikt.py`(조회 표) · `rule.py` 의 `is_loan` / `syllable_fit` / `lookup_reason` / `final_ok` · `verdict.py` 의 `_lookup` · `scan.find_split(..., allowed=)`.
- **차용어**(`reason = "loan"`, 화면 배지 ‘↪ 외래어’): 어원란에 `entlehnt` · `Lehnwort` · `Fremdwort` 가 있고 번역 차용 · 합성을 뜻하는 말이 없다. 분해가 없는 낱말에도 붙는다.
- **음절 경계**(`reason = "syllable"`): 나눈 자리가 사전의 음절 나눔에 없는 자리이면 음절 경계에서만 다시 나눠 보고(`resplit`, `first_split`), 통과하는 분해가 없으면 ‘합성어 아님’이다.
- 합성어 사전에 통째로 있는 낱말은 조회하지 않는다. 사전의 표제어(와 격·수 굴절형)가 아니면 조회할 것이 없다.
- 설정(`rule.py`): `loan = "strict"`(`"broad"` 는 ‘von lateinisch …’만 적은 낱말도, `None` 은 끔), `syllable = True`. `select_lookup.py` 로 dev 에서 골랐다.
- 정답과의 관계: 정답은 같은 파일의 `morph_type` 칸과 표제어 목록에서 나온다. 조회는 그 칸을 읽지 않고 어원 글 · 음절 나눔 · 굴절형만 읽는다. 같은 사전이라 독립은 아니다(`결과.md` 18절).
- 효과(test, 처음 보는 낱말 12,658개): 정밀도 95.3% → 96.3%, 재현율 81.0% → 80.9%, 특이도 97.6% → 98.2%, MCC 0.817 → 0.824. 통과하는 비합성어 141개 → 98개, 잘못 막은 실제 합성어 3개. 합친 12,913개는 TP 3,899 · FN 934 · FP 153 · TN 7,927.
- 남는 것: 사전에 차용 표지가 없는 외래어(`Operator → Opera + Tor`, `Kontrast`, `Parameter`)는 통과한다. 독일어 화자가 합성어로 읽는 외래어(`Supermarkt`, `Babysitter`)는 ‘외래어’라고만 나온다.
- 덤프: 조회만 바꿨으면 `augment_lookup.py on data\pred_on_s5.jsonl` · `augment_lookup.py off data\pred_off_s5.jsonl` 이 5단계 덤프에 조회를 덧붙여 `data\pred_<조건>.jsonl.new` 를 만든다(1분쯤). 확인한 뒤 `.new` 를 떼어 덮어쓴다. 1~5단계의 규칙을 바꿨으면 `predict.py` 로 통째로 다시 만든다.
- 자세한 것은 `결과.md` 18절.
