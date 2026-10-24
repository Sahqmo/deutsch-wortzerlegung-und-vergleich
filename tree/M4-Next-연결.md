# M4 — Next 연결 (`/api/tree`)

> 2026-10-24. 브라우저(M5의 `/tree` 화면) → **Next 라우트** → 조회 서비스(`tree/tree_server.py`, 포트 8001). 새 파일만 추가했고 기존 파일은 그대로다.

## 파일
| 파일 | 역할 |
|---|---|
| `src/lib/tree-schema.ts` | 요청·응답의 zod 스키마와 타입. 화면(M5)도 같은 타입을 가져다 쓴다 |
| `src/lib/tree-client.ts` | 서비스 호출(`fetchTree`, `fetchBranches`, `treeStatus`)과 오류 → 응답 변환(`treeErrorResponse`) |
| `src/app/api/tree/route.ts` | `GET /api/tree` |
| `src/app/api/tree/branches/route.ts` | `GET /api/tree/branches` |
| `src/app/api/tree/health/route.ts` | `GET /api/tree/health` |
| `src/lib/tree-schema.test.ts`, `tree-api.test.ts`, `tree-live.test.ts`, `tree-fixtures.ts` | 테스트 |

기존 `nlp-client.ts`·`/api/analyze` 는 고치지 않았고, 서비스 주소만 새 환경변수 `TREE_URL`(기본 `http://127.0.0.1:8001`)로 따로 둔다. (`NLP_URL` 은 기존 NLP 서비스용.)

## 엔드포인트
이름은 화면 쪽 camelCase(`minZipf`)다. 서비스에 보낼 때 `min_zipf` 로 바꾼다.

### `GET /api/tree?word=Regenschirm[&limit=30][&noun=true][&minZipf=0]`
입력을 요소로 나누고 요소마다 좌우 첫 가지를 준다. 응답 모양은 `TreeResponse` (`tree-schema.ts`, 서비스 명세는 `M3-조회-서비스.md`).

### `GET /api/tree/branches?key=regen&side=head|tail[&also=kranke][&limit=30][&offset=0][&noun=true][&minZipf=0]`
카드 하나의 한 쪽 한 단계(펼치기·더 보기). `key` 는 가지의 `key`(`/api/tree` 가 준 값). 응답 `BranchesResponse`.
`also`(M5 에서 추가)는 요소 카드의 나머지 키들(`/api/tree` 응답의 `keys[1:]`)을 쉼표로 이은 것이다. 요소 카드의 "더 보기"가 첫 쪽과 같은 목록에서 이어지게 한다. 글자만의 키 3개까지이고, 없으면 서비스로도 보내지 않는다.

### `GET /api/tree/health`
`{ alive, index }` — 조회 서비스가 떠 있는가, 트리 인덱스가 준비됐는가. 입력 화면에서 "서비스가 꺼져 있어요" 안내를 미리 보여줄 때 쓴다. 서비스가 꺼져 있어도 200 이다(상태가 곧 답이라서).

## 입력 검사
- Next 쪽에서 먼저 검사한다(서비스에 쓸모없는 요청을 보내지 않으려고): `word`·`key` 는 알파벳·ä ö ü ß, 2~50자(서비스와 같은 규칙), 앞뒤 공백 제거 + 유니코드 NFC 정규화.
- `limit` 1~100(기본 30), `offset` ≥ 0, `minZipf` 0~8, `noun` 은 `true|false|1|0`(기본 true), `side` 는 `head|tail`.
- 어긋나면 400 + 어느 값이 문제인지 알려 주는 한국어 문장.
- 기존 `/api/analyze` 와 다른 점: 하이픈을 받지 않고(`E-Mail` 불가) 길이 상한이 50자다. 서비스가 그렇게 정해져 있다.

## 오류 응답
모두 `{ error: 한국어 문장, reason }` 이다. 화면은 `reason` 으로 안내를 고르고, `error` 를 그대로 보여줄 수도 있다.

| 상황 | 상태 | `reason` |
|---|---|---|
| 질의가 규칙에 안 맞음 / 서비스가 입력을 거절(422) | **400** | `input` |
| 서비스에 연결 못 함(꺼져 있음) 또는 10초 안에 응답이 없음 | **503** | `unavailable` — "단어 트리 서비스(Python, 포트 8001)가 꺼져 있어요. run-tree.bat 으로 실행해 주세요. (서비스만 켜려면 tree\run-tree-service.bat)" |
| 서비스는 떠 있는데 인덱스가 없음(서비스의 503) | **503** | `no-index` — 서비스의 안내문을 그대로 전달 |
| 서비스 내부 오류(5xx 등 위에 없는 비정상 응답), **응답이 스키마에 안 맞음** | **502** | `failed` |
| 그 밖의 예기치 못한 오류 | 500 | `unknown` |

- 서비스 응답은 zod 로 검증한 뒤에만 화면에 넘긴다. 경계 수가 요소 수와 맞지 않는 응답처럼 서비스 쪽 버그가 화면으로 번지는 것을 막으려고 `links.length === elements.length − 1`, `compound 가 아니면 요소 1개` 도 검사한다.
- 서비스 호출 제한 시간은 10초(`/health` 는 1.5초), 응답은 캐시하지 않는다(`cache: "no-store"`; Route Handler 의 GET 은 Next 16 에서 기본이 동적이다).
- 호출 횟수 제한(rate limit)은 두지 않았다. `/api/analyze` 는 비공식 번역 엔드포인트를 보호하려고 두었지만, 이 서비스는 로컬 사전·인덱스만 읽기 때문이다. 배포할 일이 생기면 그때 정한다.
- 데모 모드는 없다. 서비스가 꺼져 있으면 보여줄 가짜 결과가 없고 503 안내만 나온다.

## 테스트
- **`npm test`**: 68개 통과 + 계약 테스트 6개 건너뜀(기존 38 + 새 30). `npx tsc --noEmit`, `npx next build` 통과(새 라우트 3개가 동적 `ƒ` 로 잡힘).
  - `tree-schema.test.ts`: 질의 기본값·정규화·범위·오류 문장, 응답 불변식(경계 수, compound 아닌데 요소 여럿, 모르는 `via`·`source` 거절).
  - `tree-api.test.ts`: `fetch` 를 가짜로 바꿔 라우트를 직접 부른다 — 서비스로 나가는 주소·`min_zipf` 변환·기본값, 위의 오류 표 전부, 스키마에 안 맞는 응답(`<html>` 포함) 거절, health.
  - 라우트 파일 세 개는 `@/` 별칭 대신 상대 경로로 가져온다. vitest 에 별칭 설정이 없어서, 설정 파일을 새로 만드는 대신 이 쪽을 골랐다.
- **계약 테스트(`tree-live.test.ts`)**: 실제 서비스의 응답이 스키마에 맞는지 본다. 평소엔 건너뛰고, 서비스를 띄운 뒤 `TREE_LIVE=1 npx vitest run src/lib/tree-live.test.ts`. 10가지 모양의 입력(단일어·합성어·3요소·굴절형·`unverified`·모르는 단어)과 카드 눌러 한 단계 더 뻗기를 확인한다. **통과 확인함**.
- **종단 확인**: 사용자의 `next dev`(3000번)가 이미 떠 있어서 그 서버를 그대로 썼다. 정상 경로, 400 세 가지, 서비스를 끈 뒤 503·`alive:false` 모두 표와 같게 나왔다.

## M5 로 넘기는 것
- 화면에서 쓸 타입은 `@/lib/tree-schema` 에서 가져온다: `TreeResponse`, `TreeElement`, `Branch`, `BranchesResponse`, `TreeSide`, `TreeServiceStatus`.
- (M5 에서 처리함) 서비스가 꺼져 있다는 안내문은 루트 `run-tree.bat` 을 가리키도록 바꿨다.
- 화면이 정할 값: 한 쪽에 몇 개를 보일지(`limit`), 흐리게 할 빈도 기준, `source: "corpus"`·`via: "surface"` 의 구분 표시, 소문자 요소(`arbeit`)의 대문자 표기.
