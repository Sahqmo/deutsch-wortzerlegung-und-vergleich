# verify — 합성어 판정 서비스

메인 화면(`/`)은 독일어 낱말을 쪼개 보고 **그 낱말이 정말 합성어인가**를 먼저 판정한다. 번역과 짜임 점수는 판정이 ‘합성어 맞음’일 때만 보여 준다.
이 폴더는 판정 서비스(포트 8003)와, 결과 화면 맨 아래 평가 패널이 읽는 평가 결과(`results/`)만 담는다.

## 판정 네 가지

| 판정 | 뜻 |
|---|---|
| 합성어 맞음 | 나눈 요소가 모두 실제 독일어 단어이고 마지막 요소(핵어)가 명사이며, 아래 검사에 걸리지 않았다 |
| 합성어 아님 | 고유명사, 전철·접미사가 붙은 파생어, 우연히 단어 둘로 잘린 조각, 음절 경계가 어긋난 분해, 오타로 보이는 낱말 |
| 외래어 | 사전(독일어판 Wiktionary)의 어원란이 다른 언어에서 빌려 온 말이라고 적은 낱말. 합성어인지는 따지지 않는다 |
| 확인하지 못함 | 나눌 자리를 못 찾았거나 말뭉치에 없는 낱말 |

판정은 위에서 아래로 검사한다(`rule.py`, `verdict.py`).
① 고유명사 → ② 외래어 → ③ 전철·접미사 + 별도의 단어 한 개(파생어) → ④ 요소가 실제 단어이고 핵어가 명사인가 → ⑤ 짧은 조각 → ⑥ 사전의 음절 경계 → ⑦ 철자(글자 하나만 다른 말뭉치 낱말).
나눌 자리는 합성어 사전 → 형태 분석기(HanTa) → 글자 통계(CharSplit) → 모든 자리 시도(`scan.py`) 순으로 찾는다.
문턱값은 평가 낱말의 연습용(dev) 묶음에서만 골랐다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `verify_server.py` | 판정 서비스(FastAPI, 8003). `GET /verdict?word=…`, `GET /health`. `run.bat` 이 함께 띄운다 |
| `verdict.py` | 낱말 하나를 판정한다(`judge`). 나눔은 `nlp/` 의 분해기와 합성어 사전을 쓴다 |
| `rule.py` | 판정 규칙과 문턱값(순수 함수) |
| `scan.py` | 분해기가 못 나눈 낱말의 나눌 자리 찾기 |
| `typo.py` | 철자 검사: 글자 하나만 고치면 말뭉치에 있는 낱말이 되는가 |
| `wikt.py` | 사전 조회: 어원란의 차용 표지와 음절 나눔(`nlp/data/de.parquet`) |
| `forms.py` | 요소의 표면형 → 사전에서 찾아볼 후보 꼴 |
| `gold_check.py`, `gold.py` | 결과 화면의 ‘정답과 견줘 보면’: 입력한 낱말이 평가 낱말 목록에 있으면 confusion matrix 의 어느 칸인지 알려 준다. 자료가 없으면 이 줄만 건너뛴다 |
| `results/summary.json`, `results/manual_eval.json` | 평가 패널이 읽는 수치(`/api/verify/summary`) |
| `results/manual_sample_*.csv` | 사람이 직접 o · x · ? 로 라벨링한 표본 400개와 열쇠, 채점 뒤 수정 |

판정(`verdict.py`)은 정답을 만드는 자료(`morph_type` 칸, 표제어 목록, Hunspell, DErivBase, CompoundPiece)를 읽지 않고, 정답(`gold.py`, `gold_check.py`)은 판정의 근거를 읽지 않는다. 평가가 제 답을 제가 채점하지 않게 하는 경계다. `judge()` 는 `gold_check` 를 부르지 않는다.

## 실행

저장소 루트의 `run.bat` 이 분석 서비스(8000), 판정 서비스(8003), 웹(3000)을 한 창에서 띄운다. 판정 서비스만 켜려면 `verify\run-verify-service.bat`.
판정 서비스는 `nlp\.venv` 를 같이 쓰고, `nlp/lexicon.sqlite`(합성어 사전)와 `nlp/data/de.parquet` 이 있어야 판정이 제대로 나온다. 둘 다 git 에 없고, `run.bat` 이 처음 한 번 알아서 받아 만든다(약 150MB, pyarrow 도 함께 깐다). 손으로 만드는 법과 다른 컴퓨터에서 처음 실행하는 순서는 루트 `README.md` 의 ‘다른 컴퓨터에서 처음 실행’·‘분해 사전’.
사전 조회 표(`verify/data/cache/wikt_lookup.json`)는 판정 서비스가 켜질 때 `de.parquet` 에서 만든다(처음 한 번, 수십 초).
‘정답과 견줘 보면’까지 쓰려면 `pip install -r verify\requirements.txt` 와 아래 자료가 더 필요하다.

## 자료와 출처 (`data/`, git 에 올리지 않는다)

| 폴더 | 무엇 | 라이선스 |
|---|---|---|
| `data/compoundpiece/` | CompoundPiece 의 `wiktionary` 묶음. Hugging Face `benjamin/compoundpiece` (Minixhofer 외, 2023, arXiv:2305.14214) | MIT (데이터셋 카드). 원자료 Wiktionary 는 CC BY-SA |
| `data/hunspell-de/` | Hunspell `de_DE_frami`. GitHub `LibreOffice/dictionaries` 의 `de/` | GPL v2/v3 또는 OASIS 0.1 |
| `data/derivbase/` | DErivBase v2.0 표제어 (슈투트가르트 대학 IMS) | CC BY-SA 3.0 |
| `nlp/data/de.parquet` | 독일어판 Wiktionary (kaikki/wiktextract). 합성어 사전과 사전 조회가 쓴다 | CC BY-SA 4.0 |
| `data/eval_items.jsonl` | 평가 낱말 목록(자동 정답). 위 자료로 만든다 | — |

Wiktionary 에서 온 자료를 쓰므로 합성어 사전(`nlp/lexicon.sqlite`)과 이 폴더의 결과물은 같은 조건(출처 표기 + 동일 조건 공유)을 이어받는다.
Hunspell 사전은 순수 파이썬 구현 `spylls` 0.1.7 (MPL-2.0)로 읽는다.

## 평가 요약

화면 맨 아래 ‘판정 평가 결과’ 패널이 보여 주는 값이다. 자동 정답(처음 보는 낱말 12,658개)에 사람이 직접 라벨링한 낱말을 합친 12,913개로 쟀다.

| | 합성어 맞음 | 합성어 아님 · 외래어 · 확인하지 못함 |
|---|---|---|
| 정답: 합성어 | TP 3,899 | FN 934 |
| 정답: 합성어 아님 · 없는 말 | FP 153 | TN 7,927 |

정밀도 96.2%, 재현율 80.7%, 특이도 98.1%. 사람 라벨만으로 재면 재현율 69.4%, 특이도 96.2%, 정밀도 91.7%(295개)로 더 낮다.
재현율이 낮은 가장 큰 까닭은 분해기가 나눌 자리를 못 찾는 합성어다. 한계: 정답 대부분이 같은 사전(Wiktionary)의 표기이고, 판정의 외래어·음절 검사도 같은 사전을 읽으며, 사전에 표지가 없는 외래어(`Operator`)는 합성어로 통과한다. 평가 낱말에는 일부러 만든 없는 말 4,107개가 들어 있어 특이도가 높게 나온다.

## 평가 스크립트와 긴 결과 문서

평가를 다시 돌리는 스크립트(`build_dataset.py`, `predict.py`, `run_eval.py`, `score_manual.py` 등)와 결과 문서(`결과.md`, `계획.md`)는 실행에 필요 없어서 이 폴더에서 뺐다. 커밋 `fa22087` 에 그대로 있다.

```bat
git show fa22087:verify/결과.md                 rem 읽기
git checkout fa22087 -- verify/run_eval.py      rem 필요한 파일만 되살리기 (verify/ 통째로도 된다)
```
