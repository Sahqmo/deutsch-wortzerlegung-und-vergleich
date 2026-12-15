# 독일어 합성어 상성 진단소

독일어 합성어를 분해하고 영어/한국어 대응어와 짜임 유사도를 퍼센트로 보여주는 웹앱. (일본어는 2026-11-01 에 결과에서 일단 뺐다: `nlp/pipeline.py` 의 `LANGS`. 독일어 단어 분리는 합성어 경계에서만 나누고 철자로 확인한다: `nlp/compound.py`.) LLM·API 키 없이 동작한다. 설계 배경과 점수 공식은 `설계.md`.

> **메인 화면은 번역과 점수를 보여 주기 전에 먼저 ‘이 낱말이 정말 합성어인가’를 판정한다** (합성어 맞음 · 합성어 아님 · 외래어 · 확인하지 못함). 번역과 점수는 ‘합성어 맞음’일 때만 나온다. 판정 서비스와 평가(confusion matrix)는 `verify/`(자세한 설명은 `verify/README.md`)에 있다. 단어 트리(`/tree`)는 잠시 닫아 두었다(`dev-all.mjs`·`next.config.mjs` 의 `TREE_ENABLED`).

## 실행

`run.bat` 더블클릭 (처음엔 npm/pip 설치로 몇 분). 웹(3000번), 분석 서비스(8000번), 합성어 판정 서비스(8003번)가 같이 뜨고, 코드를 고치면 둘 다 자동으로 다시 불러온다. 둘 중 하나가 죽으면 3초 뒤 다시 시작한다.

### 다른 컴퓨터에서 처음 실행

- **준비물:** Node.js 와 Python, 그리고 인터넷(처음 한 번 사전 약 150MB 내려받기, 번역기). 개발은 Node 22.20 · npm 10.9 · Python 3.13.9 · Windows 11 에서 했다. 다른 버전은 확인하지 않았다.
- **받기:** 판정 화면까지 들어 있는 최신판이 기본 브랜치 `main` 이다(2026-12-14 에 `feature/word-tree` 를 `main` 으로 합쳤다). 브랜치를 따로 고르지 않고 `git clone https://github.com/Sahqmo/deutsch-wortzerlegung-und-vergleich` 로 받으면 된다.
- **실행:** `run.bat` 을 더블클릭하면 처음에 순서대로 `npm install` → `nlp/.venv` 만들고 `pip install -r nlp/requirements.txt` → pyarrow 설치 → **합성어 사전 만들기**(독일어·영어 Wiktionary 약 150MB 를 `nlp/data/` 에 받고 `nlp/lexicon.sqlite` 를 만든다) → 서버 3개 시작. 다음부터는 이미 있는 것을 건너뛴다. 사전 만들기가 실패하면(인터넷이 끊겼을 때 등) `nlp/data` 폴더를 지우고 다시 실행한다.
- **git 에 없는 것(`.gitignore`)과 없을 때 일어나는 일:**

| 파일 | 없으면 |
|---|---|
| `nlp/lexicon.sqlite`, `nlp/data/*.parquet` | `run.bat` 이 만든다. 이 파일 없이도 서비스는 켜지지만 합성어 사전·외래어 검사·음절 검사가 빠져서 판정이 달라진다(`Schokolade` 가 합성어로 나온다) |
| `verify/data/cache/wikt_lookup.json` | 판정 서비스가 켜질 때 parquet 에서 만든다. 처음 한 번만, 수십 초 걸린다 |
| `nlp/translations.sqlite` | 번역 캐시. 없으면 낱말마다 번역기(비공식 Google 엔드포인트, 키 없음)를 부르니 인터넷이 필요하다. 발표처럼 인터넷을 믿기 어려우면 시연할 낱말을 미리 한 번씩 넣어 두거나 이 파일을 복사해 간다 |
| `verify/data/` 의 평가 자료 | 결과 화면의 ‘정답과 견줘 보면’ 줄과 평가 패널의 ‘입력한 낱말은 ○○ 칸’ 표시만 빠진다. 평가 패널의 수치는 `verify/results/` 에 들어 있어 그대로 나온다 |

- **사전 원본은 내려받는 시점의 최신판이다.** 주소가 Hugging Face 의 `resolve/main` 이라 바뀔 수 있다. 이 저장소의 평가 수치는 2026-10-07 에 받은 `de.parquet`(87,795,024 바이트, sha256 `6cc077a024d4c707e973ed254781a36ec77862e24297592de982b6425f94150d`)로 쟀다. 새로 받은 파일이 다르면 판정과 수치가 조금 달라질 수 있다.
- **Windows 가 아닐 때:** `run.bat` 은 Windows 용이다. 같은 일을 손으로 하면 된다. 이 순서는 직접 돌려 보지 않았다.

```bash
npm install
python3 -m venv nlp/.venv
nlp/.venv/bin/pip install -r nlp/requirements.txt -r nlp/requirements-lexicon.txt
nlp/.venv/bin/python nlp/build_lexicon.py
node dev-all.mjs        # 웹 3000 · 분석 8000 · 판정 8003
```

```bash
npm test                                              # 점수 계산 테스트 (TS)
cd nlp && .venv\Scripts\python -m unittest test_nlp   # 분해·정렬 테스트 (Python)
```

- 분석 서비스가 꺼져 있으면 화면이 데모 모드(Kugelschreiber / Abfahrtszeit / Krankenhaus / Handschuh)로 동작한다.
- Python 테스트 중 일부는 번역기 결과(`nlp/translations.sqlite`)를 쓴다. 캐시가 있으면 오프라인으로도 통과한다.
- 환경변수는 선택 사항이다(`.env.example`): `NLP_URL`(분석 서비스 주소), `RATE_LIMIT_PER_HOUR`(호출 제한, 배포에서만 기본 적용).

## 파이프라인

```
독일어 단어 ─ HanTa / CharSplit / wordfreq ─▶ 독일어 요소 분해 (lemma, 연결요소, 접사)
     │
     └ 번역기 ─▶ 영어·한국어·일본어 대응어
                    ├ 영어: wordfreq 로 붙여 쓴 합성어·접미사·라틴계 접두사 분리
                    ├ 한국어: 번역 후보의 한자와 음이 맞으면 한자어(hanja 표), 가타카나와 발음 뼈대가 맞으면 외래어 (Kiwi)
                    └ 일본어: fugashi + UniDic 으로 분절, 어종(和/漢/外) → 고유도
          ─▶ 요소 정렬: 번역기의 직접 번역·역번역·영어 피벗 후보 비교 (+ 자리 기준 추정)
          ─▶ 점수 계산 (src/lib/score.ts): 구조 50 · 의미 50 (토박이력은 참고용, 총점 제외)
```

| 위치 | 역할 |
|---|---|
| `nlp/translator.py` | 번역기 어댑터(`Translator` 프로토콜) + SQLite 캐시. 기본은 키 없는 비공식 Google 엔드포인트 |
| `nlp/wikt_translator.py` | 낱말 전체의 영어·한국어 번역을 독일어판 Wiktionary 번역표에서 먼저 찾고(`nlp/data/de.parquet` → `nlp/data/wikt_translations.sqlite`, 처음 한 번 만듦), 없는 언어만 번역기로 대신한다. 요소별 조회는 번역기 그대로 |
| `nlp/german.py`, `nlp/targets.py` | 언어별 분해 |
| `nlp/align.py`, `nlp/pipeline.py` | 정렬, 뜻풀이 선택, 결과 JSON 조립 |
| `nlp/server.py` | FastAPI (`POST /analyze`) |
| `src/lib/nlp-client.ts`, `src/app/api/analyze/route.ts` | 웹 → 분석 서비스 연결, 입력 검증, 호출 제한 |
| `src/lib/score.ts`, `schema.ts` | 점수 공식, zod 스키마 |
| `verify/` | 합성어 판정 서비스(8003)와 평가 결과(`results/`). `src/app/api/verify/` 가 웹과 잇는다 |
| `src/app/(main)/` | 게임형 화면 (`page.tsx`, `game/`, `globals.css`, `layout.tsx`). 아래 참고 |
| `old/` | 이전 UI 백업 2종(심플 카드형, 게임형 팝 디자인) 원본 파일. 복원 방법은 `old/README.md` |

## 분해 깊이 정책 (언어끼리 같은 깊이로 비교)
- **여러 단어가 이어진 한자어는 글자가 아니라 '단어' 단위가 형태소다.** 한국어 `진공청소기` → 진공 | 청소 | 기, 일본어 `真空清掃機` → 真空 | 清掃 | 機. 한자 한 글자씩 쪼개면 `세탁`(洗濯)이 독일어 `wasch` 하나와 짝지어질 때 2:1로 어긋나 유사도가 낮아진다. **단, 번역 결과 전체가 띄어쓰기 없는 한 단어이고 2~3글자면 한자 한 글자씩 나눈다**(한국어 `병원` → 병 | 원, 띄어 쓴 `출발 시간`은 출발 | 시간). 일본어도 같은 규칙이다(`病院` → 病 | 院, 和語 `今日`는 그대로). 용언화·형용사화 어미(`-한`, `-な`)가 붙어도 어근이 2~3글자 한자어면 같다(`불쾌한` → 불 | 쾌+한, `不快な` → 不 | 快+な). 한자 접미사(`-적`·`的`, `庫`)가 붙으면 단어 단위 그대로다. 단 한국어 한자어의 단어 경계를 얻을 때(`_sino_units`)는 이 분리를 끈다.
- 단어 경계는 번역으로 얻은 한자 표기(真空清掃機)를 일본어 분석기(UniDic)로 끊어서 얻고, 한자 한 글자 = 한글 한 음절로 한국어에 옮긴다. 그래서 같은 단어를 한국어·일본어가 같은 구조로 본다. 번역기 조회도 한자(真空) 표기로 해서 신호가 더 정확하다.
- 띄어쓰기 덩어리 통째로 한자어 매칭을 먼저 시도해서 Kiwi 가 끊어 버리는 말(`대학교`의 `대`)을 살린다. 일본 신자체가 다른 옛 글자와 겹치는 경우(証=정 ≠ 證=증)는 옛 글자의 음도 확인한다.
- **외래어 + 한자어 (마이크로파, 전자레인지, 컴퓨터실):** Kiwi 가 한 덩어리로 내놓는 말을 일본어 번역의 가타카나·한자 혼합 표기(`マイクロ波`)로 나눈다(`targets._try_mixed`). 한자 구간은 한자음 대응(波 = 파), 가타카나 구간은 발음 대응(マイクロ = 마이크로)으로 한글 음절에 붙이고 둘 다 맞아야 인정한다. 예전엔 한자 판정이 실패하고 외래어 판정이 순수 가타카나 동의어(マイクロウェーブ)의 경계를 비율로 옮겨서 `마이크 | 로파` 로 잘렸다. 외래어 경계(`_split_loan`)도 비율이 아니라 발음 뼈대가 가장 잘 겹치는 위치로 고른다(스마트폰 → 스마트 | 폰). 외래어 판정에서 `フ` 는 `ㅍ` 으로 본다(ゴルフ = 골프).
- **일본어 `記号` 토큰:** UniDic 이 `ガンマ` 를 기호로 분류해 가타카나 단어가 사라지던 문제를 고쳤다. 가타카나·한자·알파벳이 있는 토큰은 살리고 구두점만 건너뛴다.
- 한자 접미사(庫·館·機)는 UniDic 접미사로 분류되면 앞 단어에 붙은 접미사 형태소로 두고, 구조 점수의 개수 비교에서는 뺀다.
- 和語 합성어(手袋)는 읽기가 부분 읽기의 이어 붙임(연탁 허용)과 같을 때만 쪼갠다(今日=きょう 는 今+日 이 아님).
- **독일어 접사 표(`nlp/german.py`):** 분리할 수 있다고 여기는 접사를 데이터로 두고(`STRONG_PREFIXES` be·ge·er·ver·zer·ent·un·miss·ur …, `WEAK_PREFIXES` 전치사·분리 접두사, `SUFFIX_DATA` -ung·-heit·-keit·-schaft·-lich·-bar·-los·-sam·-haft·-ig·-isch·-ler·-in·-er … 와 어간 종류 v/n/vn), 접사를 뗀 나머지가 실제 단어(동사 부정형이나 명사·형용사)일 때만 쪼갠다. 접미사를 안쪽으로 벗기고(`Lehrerin` = Lehr + -er + -in) 남은 어간에서 접두사를 겹쳐 벗긴다(`unverbindlich` = un + ver + bind + -lich). 합성어 분해가 따로 떼어낸 접두사(`Ver|Gleich`)는 뒤 요소에 접두사로 붙인다. 강한 접두사는 합성어보다 빈도가 높은 말도 쪼개고(verbinden = ver + binden), 약한 접두사는 전체가 훨씬 흔하면 쪼개지 않는다. 우연한 일치는 `LEXICALIZED` 목록으로 막는다(`Nachbar`, `Verein`, `Mutter` …).
- **독일어 파생(접두사·접미사):** 접미사를 떼고 어간을 복원할 때 그대로 · +e(`Gesell` → Geselle) · 움라우트 풀기(`gefähr` → Gefahr)를 시도한다. `-schaft`·`-heit`·`-keit`·`-lich`·`-nis`는 구별력이 높아서 어간 빈도 문턱을 낮췄다(`Gesellschaft` = Geselle + -schaft). `-lich`·`-schaft` 같은 접미사는 합성어의 뒷 요소로 떼지 않는다(`ungefährlich` = un + gefähr + -lich).
- **형용사 어미를 접미사 형태소로:** 영어 `-less/-ful/-able/-ous/-ish/-ive/-ic/-ize`(`harm+less`), 한국어 용언화·형용사화 어미(`무해+한`, `부정+적`), 일본어 `な`·`に`(`無害+な`)를 접미사로 둔다. 독일어 `-lich` 와 짝지어져 파생 접미사 평행성 가산점을 받는다.
- **영어 접미사 어간 복원:** 접미사를 떼고 원래 단어를 되살린다(`import+ance`, `clos(e)+ure`, `entr+ance` → enter, `centr+al` → center). 모음 뒤의 r 은 건드리지 않는다(`general`).
- **영어 라틴계 접두사:** `de-part-ure` 처럼 접두사+어근+접미사로 쪼개 독일어 ab-fahr-t 와 깊이를 맞춘다. 남는 부분이 흔한 영단어이고 전체는 굳어진 흔한 단어(report, detail…)가 아닐 때만 쪼갠다.
- **영어 라틴·그리스계 어근 표:** `nlp/targets.py` 의 `LATIN_PREFIXES`(접두사, 자음 앞에서 바뀐 모양 ac-/ap-/col-/im- … 포함), `BOUND_ROOTS`(자유 단어가 아닌 결합형 어근: pare, scribe, ceive, dict …), `EN_STEM_ALT`(어간 변형 script→scribe)에 모아 둔다. `comparison` → com + par + -ison, `description` → de + script + -ion. `-ion`·`-ison`·`-ent`·`-ant` 는 뗀 어간이 접두사+어근 구조일 때만 접미사로 인정해서 `million`·`student` 같은 말은 그대로 둔다. 짧거나 모양이 바뀐 접두사(in-, im-, ap- …)는 어근이 결합형일 때만 써서 `import` 같은 말을 쪼개지 않는다.

## 분해 사전 (선택): 독일어·영어
> 분석 서비스는 이 사전 없이도 돌지만, 합성어 판정 서비스(`verify/`)는 이 사전과 `nlp/data/de.parquet` 을 읽는다. `run.bat` 이 처음 한 번 자동으로 만든다(위 ‘다른 컴퓨터에서 처음 실행’).
합성어 경계는 규칙(CharSplit·빈도)만으로는 드문 말에서 자주 놓친다(정답 표의 어려운 집합에서 약 28%만 맞고 70%는 통째로 남았다). 그래서 **독일어 Wiktionary 어원**에서 만든 사전을 규칙보다 먼저 조회한다. 사전에 없는 말(신조어 등)과 사전 파일이 없는 환경은 지금까지의 규칙으로 처리한다.

```bash
cd nlp
.venv\Scripts\pip install -r requirements-lexicon.txt    # 사전을 만들 때만 필요 (pyarrow)
.venv\Scripts\python build_lexicon.py                     # 원본(독일어 약 88MB + 영어 약 64MB)을 nlp/data/ 에 받고 nlp/lexicon.sqlite 를 만든다 (영어를 빼려면 --no-english)
```

- 원본은 Hugging Face `yuanxin112/wiktionary-morph`(de, kaikki.org/wiktextract 기반)다. 사전에는 세 가지가 들어간다(`nlp/lexicon.sqlite` 약 11MB, 만드는 데 몇 초).
  1. **합성어 분해 (어원 문장 파싱, 약 3.8만 개):** "Determinativkompositum aus den Substantiven Bund und Anwaltschaft sowie dem Fugenelement -es" 같은 문장에서 구성요소·연결요소를 뽑고(`parse_etymology`), 입력 단어의 표면 조각에 맞춘다(`align`: Grenzkosten → Grenz|Kosten, Gänsefeder → Gäns|Feder). 합성어 4.1만 개 중 91%.
  2. **합성어 보강 (파생어 목록, 약 7.8만 개, `source = derived-list`):** 어원 문장이 없는 단어는, 항목 X 의 `derived` 목록에 W 가 있고 W 가 X 로 시작하거나 끝나며 나머지가 사전 단어일 때 W = X + 나머지로 본다. 정답 표에서 추정한 경계는 거의 전부 맞았다(711/713). 어원 사전과 겹치면 어원 쪽이 우선한다.
  3. **파생어 접사 (약 1.2만 개):** 파생어 어원 문장은 형식이 제각각이라 구성요소는 읽지 않고 하이픈 표기 접사(`-ismus`, `ver-`)만 뽑는다(`parse_derivation`). 규칙의 접사 표에 없는 외래 접사(-ismus, -ation, -ator …)나 규칙이 놓치는 말(tödlich = Tod + -lich)을 `split_affixes`가 먼저 적용하고, 접사를 뗀 어간은 다시 규칙으로 풀어 안쪽 접사를 찾는다. `-e`, `-en` 같은 어미 수준 접미사는 떼지 않는다(`TRIVIAL_SUFFIXES`).
- 사전의 분해는 한 단계라서, 조각을 다시 조회해 더 쪼갠다(`german._split_by_lexicon`). 접두사·접미사의 나머지는 `SUFFIX_DATA` 접사 표가 맡는다.
- **라이선스:** 원본이 CC-BY-SA-4.0 이라 `lexicon.sqlite` 도 같은 조건(출처 표기 + 동일 조건 공유)을 이어받는다. 저장소에는 넣지 않는다(`.gitignore`). **공개 배포 전에 라이선스를 다시 확인할 것.**
- 한계: Wiktionary 에 실린 말만 풀린다. 사전 파일을 다른 곳에 만들었으면 환경변수 `LEXICON_PATH` 로 가리킨다(분석 서버가 파일을 열고 있으면 덮어쓸 수 없다). 정답 표 단어 중 사전에 있는 비율은 쉬운 집합 74%, 어려운 집합 40% 였다(사전에 있으면 98~99% 일치하지만, 정답 표가 같은 출처라 정확도의 증거는 아니다). 파생어 접사로 접미사를 떼면 어간의 기본형(`töd` ← Tod)은 못 되살리는 경우가 있다.

### 영어
독일어와 같은 원본의 영어판(`en`)을 쓴다. 영어 규칙(접두사·접미사 표)만으로는 정답 표(MorphBench-EN 접사 분리)에서 접사를 35%밖에 못 찾고 64%를 통째로 남겼다.
- **영어 분해 사전 (약 3.5만 개):** 영어 Wiktionary 어원 문장의 `From fearful + -ness.` 와 구조화된 `decomposition` 필드에서 접두사·어근·접미사를 읽고(`parse_en_etymology`, `en_tokens_from_decomposition`) 단어 철자에 맞춘다(`align_en`: happiness ← happy + -ness). 어근이 다시 파생어면 한 번 더 풀어서 안쪽 접사를 찾는다(fearfulness → fear + -ful + -ness). 안쪽으로 풀 때는 어근이 흔한 자유 단어(zipf ≥ 4)이고 접사가 두 글자 이상일 때만 한다(happy = hap + -y, see + -n 은 풀지 않는다).
- **정적 접두사 표 (`nlp/targets.py` `STATIC_PREFIXES`, 사전 파일 없이도 동작):** 라틴계(re-, con-/com-, dis-, de-, ex-, pre-, pro-, sub-, trans-, inter-, extra-, contra-, counter-, multi-, semi-, non-, un- …), 그리스계(anti-, auto-, bio-, micro-, hyper-, meta-, pseudo-, photo- …), 게르만계(over-, under-, out-, mis-, fore-, mid- …). 남는 부분이 자유 단어(re-, de- 같은 짧은 접두사는 더 흔한 단어)이고 전체가 흔한 단어(zipf ≥ 4.5)가 아니면 쪼갠다(reconstruct → re + construct, pseudoscience → pseudo + science, extraordinary → extra + ordinary). 복수형(exchanges)은 단수형의 빈도도 보고, 접두사처럼 보이지만 굳은 말(comfort, parasite …)은 `NO_PREFIX_SPLIT` 로 막는다. in-/im- 은 우연한 일치가 많아(import, inch) 목록에 넣지 않았다.
- **지키는 정책:** 흔한 단어인데 어근이 자유 단어가 아니면(`happy`) 쪼개지 않고, 굳어진 흔한 단어에 붙은 접두사(`report` = re + port)도 규칙과 같이 쪼개지 않는다. 굴절(-ed, -s)은 짜임이 아니라서 뺀다. 철자가 같은 항목이 여럿이면 어근이 더 흔한 쪽을 고르고, `-ing` 형태(`resting`)는 규칙의 rest + -ing 을 따른다.
- **사전에서 배운 접사 (`en_affix`):** 사전에 없는 드문 말을 위해, 사전에 자주 나온 접사(접두사 n≥12, 접미사 n≥30; `-ed`·고유명사형 `-an`·`-ian` 등은 제외)를 규칙의 접사 후보로 쓴다. 남는 부분이 자유 단어일 때만 쪼개고 흔한 단어는 그대로 둔다(`unspectral` → un + spectral, `semibenevolent`, `cannonry`).
- **효과 (정답 표에서 접사를 찾은 비율 / 통째로 남은 비율):** 쉬운 집합 35% / 64% → 60% / 37%, 어려운 집합(어근도 드문 말) 1% / 98% → 14% / 83%. 사전에 있는 정답 단어는 쉬운 집합 21%, 어려운 집합 11% 뿐이다(데이터셋이 영어 전체가 아니라 약 9.8만 단어라서). 어려운 집합은 어근 자체가 드문 말이라 규칙이 보수적으로 남겨 둔다.
- 영어판 Wiktionary 전체 덤프는 약 3.3GB 이고 독일어판과 같은 방식으로 늘릴 수 있지만 받지 않았다.

## 분석 후보와 최종 선택
한자어는 어떻게 끊느냐에 따라 짝짓기와 점수가 달라진다(`Kühlschrank` 의 냉장 | 고 ↔ 냉 | 장고). 그래서 한국어·일본어 한자어(띄어쓰기 없는 한자 2~4글자)는 **경계 조합을 전부 후보로** 만든다(n 글자면 2^(n-1) 개: 냉장고 → 냉장고 / 냉 | 장고 / 냉장 | 고 / 냉 | 장 | 고).
- **Python** (`nlp/targets.py` `ko_candidates`·`ja_candidates`, `nlp/pipeline.py`): 기본 분석과 다른 후보마다 정렬까지 해서 `candidates` 로 돌려준다. 후보를 만들지 않는 경우: 한자어가 아닌 말(볼펜, ボールペン), 5글자 이상, 영어.
- **TypeScript** (`src/lib/select.ts` `selectBestTargets`, `route.ts`): 같은 점수 공식(`score.ts`)으로 기본 분석과 후보를 채점해 가장 높은 것을 고르고, 고른 분석이 그 언어의 결과 자리를 대신한다. 점수 공식은 한 곳에만 둔다.
- **한 덩어리 후보는 고르지 않는다:** 쪼개지 않은 후보(형태소 1개)는 독일어 요소 전체와 대응어 전체를 '같은 뜻' 한 그룹으로 묶어 단어 전체의 번역이 같다는 사실만으로 만점에 가깝게 나온다(Mehrheit ↔ 다수 98점 vs 다 | 수 84점). 짜임을 비교한 점수가 아니라서 선택에서 뺀다. `selection.options` 에는 `excluded` 로 남고 툴팁에 "한 덩어리라 제외"로 보인다.
- **기본 우대:** 후보가 기본 분석보다 `DEFAULT_MARGIN`(3점) 이상 높아야 바꾼다. 점수만 최대화하면 잘게 쪼개 짝을 많이 만드는 쪽으로 쏠리기 때문이다. 선택 결과는 `selection`(고른 분석, 기본 분석 점수, 후보별 점수)에 남는다. 후보를 비교했으면 언어 카드에 항상 줄이 뜨고(기본 분석이 골라졌으면 "후보 N개를 비교했고 기본 분석이 가장 잘 맞았어요", 아니면 "기본 … N% → M%"), "왜 이렇게 나왔어?" 안에 후보별 점수가 나온다.
- 따라서 표시되는 점수는 "기본 깊이의 유사도"가 아니라 **"가장 잘 맞는 분석에서의 유사도"**, 곧 후보 중 최고점이다. 테스트 데이터: `src/lib/__fixtures__/` (분석 서비스 출력을 저장한 것).

## 쪼갤 수 없는 단어는 진단하지 않는다
독일어 단어가 형태소 1개(`Zeitung`, `Bibliothek`, `Finger` …)로 판정되면 비교할 짜임이 없어서 어느 언어든 100% 근처가 나온다. 그래서 `nlp/pipeline.py`가 번역기를 부르기 전에 멈추고, `/api/analyze`가 422와 안내 문구(`src/lib/guards.ts`)를 돌려주고, 화면은 로딩 연출을 기다리지 않고 바로 메인으로 돌아와 문구를 보여준다. 파생어라도 어간+접미사로 쪼개지면(`Gesundheit`) 진단한다. 어휘화된 말(`Zeitung`, `Verein`)과 분해기가 놓친 합성어는 단일 단어로 판정되니, 문구에도 그 가능성을 적어 두었다.

## 정렬 보정과 뜻풀이 선택
- **양쪽이 파생어면 형태소 단위로 한 번 더 정렬한다.** 독일어 `Mehr + -heit` 와 영어 `major + -ity` 는 각각 한 단위라서 단위끼리만 짝지으면 '전체 = 전체, 같은 뜻' 한 그룹(100점)이 된다. 어근과 접미사가 모두 있는 단위끼리 짝지어졌으면 어근 ↔ 어근(번역 증거가 있으면 그것, 없으면 자리 기준 추정 related), 접미사 ↔ 접미사(뜻풀이 표지 `affixes.py` 가 같은 기능이면 same, 아니면 related)로 나눈다(`align._refine_parallel_derivations`). 예: Mehrheit ↔ majority 100 → 90, Lehrer ↔ teacher 는 어근도 same 이라 100 그대로.
- **위치 기반 추정은 자리가 같을 때만.** 번역기 신호로 짝이 안 지어진 요소는, 핵심어(마지막 요소)는 핵심어끼리, 수식어는 수식어끼리만 묶는다. 수식어 `Staub`가 핵심어 자리의 `기`(機)와 짝지어지는 엉뚱한 대응을 막고, 짝이 없으면 '없음/추가'로 남긴다.
- 독일어가 한 단어인데 대응어가 여러 요소면 뜻은 같음으로 본다(짜임 차이는 구조 점수가 반영).
- **뜻풀이는 영어로 둔다.** 번역기를 한 번 더 거쳐 한국어로 옮기면 `Ein → 'A' → 라`, `Gang → 'course' → 강의` 같은 엉뚱한 뜻이 나온다. 영어 뜻을 그대로 보여주고, 문법 기능을 나타내는 접미사 표지(명사화·축소 등)만 한국어로 둔다. 영어 대응어의 형태소는 그 자체가 영어라 뜻풀이를 비운다.
- **독일어 요소의 영어 뜻은 증거로 고른다.** 번역기에 단어 하나만 물으면 `Kugel → bullet`처럼 드문 뜻부터 나온다. ① 전치사·불변화사(`ein`, `aus`, `um`, `vor` …)는 `nlp/pipeline.py`의 `PARTICLE_GLOSS` 표에서 가져오고, ② 세 언어 정렬에서 대응어와 영어 번역 후보가 겹친 뜻(ball)을 우선하고, ③ 증거가 없으면 영어에서 더 흔한 뜻을 고른다. 후보는 **그 요소의 품사와 같은 번역기 사전 항목**만 쓴다(HanTa 로 독일어 품사를 판정, 번역기 응답의 품사별 묶음 사용). 문장 번역 결과가 섞여 드는 `Ein → A` 같은 잡음이 빠지고, 사전이 앞에 둔 후보에도 점수를 준다. 대응어(한국어·일본어) 형태소도 명사 항목이 있으면 그것을 우선한다.
- 접두사를 뗀 명사는 명사로 취급한다(`Abfahrt` → ab + Fahrt).

## 화면 (게임형 UI, 차분한 독일풍 모던 스타일)
외형은 흑·적·금(독일 국기 색을 한 톤 눌러서)을 포인트로 쓴 차분한 모던 스타일이다. DIN 계열 활자(Barlow Condensed), 방안지 배경, 바우하우스 도형, 상단 흑·적·금 띠, 점수 인장(`GEPRÜFT`), 독일어 캡션(`Eingabe`, `Ergebnis`, `Bausteine`, 등급별 독일어 부제)이 독일스러움을 살짝 더한다. 이모지 대신 도형 기호를 쓴다.

인트로(단어 투입구·예시 단어·도감) → 로딩(검체 검사 연출: 절단선·눈금자·4단계 체크리스트) → 결과(분해 블록·시상대·언어별 카드·블록 맞추기) 한 페이지 흐름. 결과는 `/?w=단어` 링크로 공유할 수 있고, 진단한 단어는 브라우저 도감(localStorage)에 쌓인다. 언어 카드는 유사도 순으로 정렬된다.

| 위치 | 역할 |
|---|---|
| `src/app/(main)/page.tsx` | 화면 단계(인트로/로딩/결과) 상태 관리, 호출, 도감 저장 |
| `src/app/(main)/game/` | `Intro`, `Loading`, `Result`, `LangCard`, `BlockLanes`, 등급 문구(`grades.ts`), 도감(`history.ts`) |
| `src/app/(main)/globals.css` | 디자인 토큰과 스타일 (라이트/다크 자동) |

## 순위
같은 퍼센트(화면에 보이는 정수)는 **공동 순위**(1·1·3 방식)로 표시한다. 언어 카드는 "공동 1위", 시상대는 같은 높이(글자 없이 숫자만), 결과 문구는 "가장 닮은 언어는 영어 · 한국어 (공동 1위)", 복사 텍스트도 같다. 계산은 `src/lib/rank.ts`(`competitionRanks`).

## 점수 표시 정책 (탐색 지표)
점수는 언어학적으로 검증된 측정치가 아니라 **탐색 지표**다. 평가 데이터로 가중치를 정한 적이 없고, 화면과 공유 텍스트에도 그렇게 적는다(링 캡션 `SCHÄTZUNG`, 하단 안내문, 복사 텍스트 머리말).
- **총점 = 구조 50점 + 의미 50점.** 구조는 짜임 종류(10)·요소 대응(20)·핵심어 자리(10)·접사 평행(5)·순서(5), 의미는 핵심어 뜻(30)·수식어 뜻(20)으로 나뉘고, 카드의 "점수 자세히"에 하위 항목 막대로 보인다. 이 단어에 해당 없는 항목(짝이 하나뿐이면 순서, 독일어에 접미사가 없으면 접사 평행, 수식어가 없으면 수식어 뜻)의 배점은 같은 쪽 다른 항목에 나눠 준다. 통째로 합쳐진 짝(Hand+Schuh ↔ glove)은 요소끼리 뜻을 나눠 세고, 영어 번역을 거쳐서만 확인된 짝은 85%, 철자로만 확인된 짝은 60%만 센다(정렬이 붙이는 `strength`). 공식과 검산은 `설계.md` 6절. 토박이력(외래어인지)은 짜임의 유사도가 아니라 대응어의 속성이라 계산해서 보여주되 총점에는 넣지 않는다(카드에서 "참고 · 총점에 넣지 않아요"로 떨어져 보인다).
- **번역 근거 없이 자리만 보고 짝지은 요소는 의미 점수 0.** 정렬(`nlp/align.py`)이 핵심어↔핵심어·수식어↔수식어로 추정해서 묶은 그룹과, 번역 증거가 없는 파생어 어근에 `basis: "position"` 을 붙이고, `score.ts` 가 이를 0점으로 센다. 화면의 블록 맞추기에는 '비슷' 대신 점선 스티커 '자리로 추정'이 뜨고, 말풍선과 "왜 이렇게 나왔어?"에 이유가 나온다. 뜻이 실제로 대응해도 근거가 없으면 0이다(Schreiber ↔ 펜). 구조 점수는 자리 기준 짝도 그대로 센다.
- **영어의 라틴·그리스 어근은 어원 대응표로 근거를 보탠다.** `nlp/etym_roots.tsv`(AI 가 만든 256개, 검증 전)의 원래 뜻을 번역 근거에 더해서 `Mehr ↔ major`(라틴어 maior '더 큰') 같은 짝을 잇는다. 강도는 영어를 거친 짝과 같은 85%. 자세한 규칙은 `설계.md` 6절.
- 한자어 분석 후보 중 최고점을 고르므로 표시 점수는 후보 중 최고점이고, 기본 분석 점수와 후보별 점수를 함께 보여준다(위 "분석 후보와 최종 선택").

## 호출 제한
`POST /api/analyze` 는 배포(production)에서만 IP별 시간당 60회로 제한한다(`RATE_LIMIT_PER_HOUR`로 조절). 개발 서버(`run.bat`, `npm run dev`)에서는 꺼져 있다. 개발 중에 켜 보려면 `RATE_LIMIT_PER_HOUR`를 지정하면 된다. 서버 메모리에 세는 방식이라 서버를 다시 시작하면 초기화되고, 형식이 맞는 요청은 성공·실패·캐시 여부와 상관없이 한 번씩 센다.

## 자료와 출처
이 저장소의 결과물(합성어 사전, 평가 낱말 목록과 정답, 평가 수치)은 아래 자료를 바탕으로 만들었다. 원본 자료는 저장소에 넣지 않는다(`.gitignore`). 이 저장소의 코드에는 아직 별도의 라이선스 파일을 두지 않았다.

| 자료 | 쓰임 | 라이선스 |
|---|---|---|
| 독일어·영어판 Wiktionary (kaikki.org / wiktextract 가 가공, Hugging Face `yuanxin112/wiktionary-morph`) | 합성어 사전(`nlp/lexicon.sqlite`), 외래어·음절 검사, 평가 정답 | CC BY-SA 4.0 (출처 표기 + 동일 조건 공유) |
| CompoundPiece `wiktionary` 묶음 (Minixhofer 외, 2023, Hugging Face `benjamin/compoundpiece`) | 평가 정답 | MIT (원자료 Wiktionary 는 CC BY-SA) |
| Hunspell `de_DE_frami` (GitHub `LibreOffice/dictionaries`) 와 읽기 도구 `spylls` | 평가 정답, 비교 기준선 | GPL v2/v3 또는 OASIS 0.1, `spylls` 는 MPL-2.0 |
| DErivBase v2.0 표제어 (슈투트가르트 대학 IMS) | 평가 정답 | CC BY-SA 3.0 |
| MorphoLex-en (Sánchez-Gutiérrez 외, 2018) | 영어 트리(`/tree-en`, 지금은 닫아 둠) | CC BY-NC-SA 4.0 (비상업) |
| 비공식 Google 번역 엔드포인트 | 독일어 낱말의 영어·한국어 대응어 | 약관상 개인 프로토타입용 (위 ‘알아둘 점 / 한계’) |

분해와 분석에는 HanTa, CharSplit(`compound-split`), wordfreq, Kiwi(`kiwipiepy`), `hanja`, fugashi + UniDic 을 쓴다. 각 도구의 라이선스는 해당 프로젝트를 따른다. 자세한 출처와 평가 방법은 `verify/README.md`.
화면 맨 아래에도 같은 취지의 출처 한 줄이 있다(`src/app/(main)/game/EvalPanel.tsx`).

## 알아둘 점 / 한계
- 비공식 번역 엔드포인트는 약관상 개인 프로토타입용이다. 공개 배포 시 `Translator` 를 공식 Cloud Translation 구현이나 로컬 번역 모델로 교체할 것.
- 번역기는 단어 하나를 맥락 없이 번역하므로 대응어가 가장 일반적인 뜻으로 고정된다(예: Handschuh → 일본어 グローブ).
- 정렬은 휴리스틱이다. `confidence` 가 낮은 항목은 화면에 경고가 뜬다. 점수는 `score.ts` 의 고정 공식이 계산한다(위 "점수 표시 정책").
- 영어 hospital은 한 덩어리라 독일어 `Krankenhaus`(krank+Haus)와 한 그룹으로 묶이고, 한국어 `병원`·일본어 `病院`은 한 글자씩 나뉘어 krank = 병/病, Haus = 원/院으로 짝지어진다.
- 라틴계 어근이 자유 단어가 아닌 경우(`prefer`)는 쪼개지 않는다. `우체국`(郵便局) 같은 일본식 한자어는 한자어로 인식하지 못한다. 한자어와 외래어가 섞인 말은 일본어 번역의 가타카나·한자 혼합 표기가 있으면 나눈다(아래). 그 표기가 없거나 고유어가 섞인 `비닐봉지`·`축구장` 같은 말은 한 덩어리로 남는다.
- 독일어 뜻풀이는 정렬 증거가 약하면 영어 빈도로 고르기 때문에 틀릴 수 있다(`Führerschein`의 `Schein` → 특허).
