# 영어 단어 가지치기 트리 (`/tree-en`)

> 2026-11-01. 독일어 트리(`/tree`)를 복사해 만든 영어판. 화면의 캔버스·엔진(`src/app/(main)/tree/TreeCanvas.tsx` 등)은 같이 쓴다.

## 분리 방식
- 자료: **MorphoLex-en** (Sánchez-Gutiérrez et al. 2018, <https://github.com/hugomailhot/MorphoLex-en>). 약 6.8만 단어를 접두사 `<trans<`·어근 `(port)`·접미사 `>ion>` 로 나눈 분해. 어근은 원형으로 정규화돼 있다(import = in- + port, describe = de- + script). 그래서 트리의 키는 철자가 아니라 이 형태소다.
- **라이선스: CC BY-NC-SA 4.0** — 비상업·출처 표기·동일 조건. 원자료(`data/`)와 인덱스(`tree_en.sqlite`)는 저장소에 넣지 않는다(.gitignore). 화면 입력 화면 아래에 출처를 적었다.
- 단어마다 **바깥쪽 접사부터 한 겹씩 벗겨** 직접 성분 둘로 나눈다(`build_en_index.py` 의 `split_point`): transportation = transport + -ion, transport = trans- + port, unhappiness = unhappy + -ness, biology = bio+log + -y, rainbow = rain + bow.
- 앞 성분 → 오른쪽 가지(head), 뒤 성분 → 왼쪽 가지(tail). 그래서 가운데 `port` 의 오른쪽에 -able(portable), 왼쪽에 trans-(transport)·in-(import)이 뻗고, transport 를 누르면 -ion(transportation)이 이어진다.
- 키: 단어 = `transport`, 접두사 = `trans-`, 접미사 = `-ion`, 단어가 아닌 어근 = `spect`, 단어가 아닌 중간 어간 = `bio+log`.
- 같은 분해를 가진 철자(alienate · alienating · alienated)는 한 단어로 묶고 가장 짧은 철자를 대표로, 빈도(wordfreq)는 합산한다. 형태소·중간 어간 카드의 크기는 그 위에 지은 말 중 가장 흔한 말의 빈도.
- 입력은 단어(transportation)든 조각(spect, trans, -ion)이든 된다. 단어면 형태소마다 요소 탭이 생긴다.

## 실행
```
nlp\.venv\Scripts\python.exe -m pip install openpyxl     # 처음 한 번 (빌드에만 필요)
nlp\.venv\Scripts\python.exe tree_en\build_en_index.py     # data\MorphoLEX_en.xlsx → tree_en.sqlite (몇 초)
run.bat                                                    # 8002 영어 서비스도 같이 뜬다. http://localhost:3000/tree-en
```
원자료가 없으면 <https://github.com/hugomailhot/MorphoLex-en/raw/master/MorphoLEX_en.xlsx> 를 `tree_en/data/` 에 받는다.

## 파일
| 파일 | 역할 |
|---|---|
| `build_en_index.py` | MorphoLex → `tree_en.sqlite` (node·edge 는 독일어와 같은 모양 + form·elements) |
| `tree_en_lookup.py`, `tree_en_server.py` | 조회 서비스(포트 8002). 응답 모양은 독일어 서비스와 같다 |
| `run-tree-en-service.bat` | 서비스만 켜기 |
| `src/app/api/tree-en/**` | Next API (`TreeEnQuerySchema` · `BranchesEnQuerySchema`, `tree-client.ts` 의 `lang: "en"`) |
| `src/app/(main)/tree-en/**` | 화면: TreeEnApp · TreeEnIntro · TreeEnView (독일어 것을 복사해 문구·API 만 바꿈) |

## 한계 (아직 안 한 것)
- 같은 철자의 다른 어근을 구분하지 못한다: MorphoLex 가 `port`(나르다)와 항구·문의 port 를 같은 `(port)` 로 적는다. `log`(biology 의 logos)와 통나무 log 도 같다.
- 어원 분해라 지금 뜻과 다를 수 있다(understand 는 한 덩어리로 돼 있어 문제가 덜하지만, describe = de- + script 처럼 철자만 봐서는 안 보이는 분해가 많다). 화면에 "어원으로만 보이는 짜임" 표시는 아직 없다.
- MorphoLex 에 없는 단어(약 6.8만 밖)는 쪼개지 않는다. Wiktionary 보충·철자 확인(이형태 표)은 다음 단계.
- 확인(테스트·화면)은 하지 않았다.
