import { z } from "zod";

/** 단어 가지치기 트리: 조회 서비스(tree/tree_server.py)와 주고받는 값의 모양. 명세는 tree/M3-조회-서비스.md */

export const TREE_SIDES = ["head", "tail"] as const;
export const TREE_LIMIT = { min: 1, max: 100, default: 30 } as const;
export const TREE_MAX_ZIPF = 8;

/** 서비스와 같은 규칙: 알파벳·ä ö ü ß, 2~50자 (공백·하이픈·숫자 불가) */
export const TREE_WORD_RE = /^[A-Za-zÄÖÜäöüß]{2,50}$/;
export const TREE_WORD_MESSAGE = "독일어 단어 하나를 글자만으로 입력해 주세요. (알파벳·ä ö ü ß, 2~50자, 공백·하이픈·숫자는 안 돼요)";

// ───────────── 요청(브라우저 → /api/tree…) ─────────────

const letters = (message: string) =>
  z
    .string({ error: message })
    .transform((s) => s.trim().normalize("NFC"))
    .pipe(z.string().regex(TREE_WORD_RE, message));

const flag = (name: string, fallback: boolean) =>
  z
    .enum(["true", "false", "1", "0"], { error: `${name} 은 true 또는 false 여야 해요.` })
    .transform((v) => v === "true" || v === "1")
    .default(fallback);

const limit = z.coerce
  .number({ error: "limit 은 숫자여야 해요." })
  .int("limit 은 정수여야 해요.")
  .min(TREE_LIMIT.min, `limit 은 ${TREE_LIMIT.min}~${TREE_LIMIT.max} 사이여야 해요.`)
  .max(TREE_LIMIT.max, `limit 은 ${TREE_LIMIT.min}~${TREE_LIMIT.max} 사이여야 해요.`)
  .default(TREE_LIMIT.default);

const minZipf = z.coerce
  .number({ error: "minZipf 는 숫자여야 해요." })
  .min(0, `minZipf 는 0~${TREE_MAX_ZIPF} 사이여야 해요.`)
  .max(TREE_MAX_ZIPF, `minZipf 는 0~${TREE_MAX_ZIPF} 사이여야 해요.`)
  .default(0);

/** GET /api/tree?word=Regenschirm[&limit=30][&noun=true][&minZipf=0] */
export const TreeQuerySchema = z.object({
  word: letters(TREE_WORD_MESSAGE),
  limit,
  noun: flag("noun", true),
  minZipf,
});

/** 요소가 가진 다른 키의 최대 개수 (/tree 응답의 keys[1:]) */
export const TREE_MAX_ALSO = 3;
const ALSO_MESSAGE = `also 는 쉼표로 구분한 글자만의 키여야 해요. (${TREE_MAX_ALSO}개까지)`;

const also = z
  .string({ error: ALSO_MESSAGE })
  .default("")
  .transform((s) =>
    s
      .split(",")
      .map((k) => k.trim().normalize("NFC"))
      .filter(Boolean),
  )
  .pipe(z.array(z.string().regex(TREE_WORD_RE, ALSO_MESSAGE)).max(TREE_MAX_ALSO, ALSO_MESSAGE));

/** GET /api/tree/branches?key=regen&side=head[&also=regenn][&limit=30][&offset=0][&noun=true][&minZipf=0] */
export const BranchesQuerySchema = z.object({
  key: letters("key 는 글자만으로 된 단어여야 해요."),
  side: z.enum(TREE_SIDES, { error: "side 는 head 또는 tail 이어야 해요." }),
  also,
  limit,
  offset: z.coerce
    .number({ error: "offset 은 숫자여야 해요." })
    .int("offset 은 정수여야 해요.")
    .min(0, "offset 은 0 이상이어야 해요.")
    .default(0),
  noun: flag("noun", true),
  minZipf,
});

// ───────────── 영어 트리(/api/tree-en) ─────────────
// 입력은 단어 또는 형태소(spect, trans-, -ion). 키는 형태소 표기를 그대로 쓴다: transport, trans-, -ion, bio+log

export const TREE_EN_WORD_RE = /^-?[A-Za-z]{1,40}-?$/;
const EN_WORD_MESSAGE = "영어 단어(또는 형태소) 하나를 글자만으로 입력해 주세요. (1~40자, 공백·숫자는 안 돼요)";
const EN_KEY_RE = /^-?[a-z]+(?:\+[a-z]+)*-?$/;

const enText = (re: RegExp, message: string) =>
  z
    .string({ error: message })
    .transform((s) => s.trim().toLowerCase())
    .pipe(z.string().max(60, message).regex(re, message));

export const TreeEnQuerySchema = TreeQuerySchema.extend({ word: enText(TREE_EN_WORD_RE, EN_WORD_MESSAGE) });
export const BranchesEnQuerySchema = BranchesQuerySchema.extend({ key: enText(EN_KEY_RE, "key 가 올바르지 않아요.") });

export type TreeQuery = z.output<typeof TreeQuerySchema>;
export type BranchesQuery = z.output<typeof BranchesQuerySchema>;

// ───────────── 응답(조회 서비스 → Next → 화면) ─────────────

export const BranchSchema = z.object({
  key: z.string().describe("인덱스 키(소문자 기본형). 이 카드를 펼칠 때 /branches 에 넘긴다"),
  display: z.string().describe("합성어 전체의 표기 (Regenschirm)"),
  part: z.string().describe("카드에 쓸 글자 = 합성어에서 부모 요소를 뺀 나머지. head: 뒷부분, tail: 앞부분"),
  link: z.string().describe("가지선 위에 끼울 연결요소(s, n, en …). 없으면 빈 문자열"),
  via: z.enum(["lemma", "surface"]).describe("lemma=기본형으로 맞음, surface=말 모양만 같음(Fall → Fallschirm)"),
  source: z.enum(["wiktionary", "corpus", "morpholex"]).describe("corpus 는 사전 밖에서 보충한 것이라 오류가 더 많다. morpholex = 영어 트리(MorphoLex-en)"),
  zipf: z.number().describe("빈도(zipf 척도, 10억 단어당 빈도의 log10). 0 이면 코퍼스에 없음. 카드 크기에 쓴다"),
  more: z.object({ head: z.number().int().nonnegative(), tail: z.number().int().nonnegative() }).describe("이 카드 아래 가지 수(펼칠 수 있는지)"),
});

export const BranchListSchema = z.object({
  total: z.number().int().nonnegative().describe("필터를 거친 전체 개수 (items 는 그중 한 쪽)"),
  offset: z.number().int().nonnegative(),
  items: z.array(BranchSchema).describe("빈도 높은 순"),
});

export const TreeElementSchema = z.object({
  text: z.string().describe("요소 카드의 글자(입력 철자에서 자른 것)"),
  key: z.string(),
  keys: z.array(z.string()).min(1).describe("조회에 쓴 인덱스 키들(기본형·표면형 중 인덱스에 있는 것)"),
  zipf: z.number(),
  known: z.boolean().describe("빈도가 있거나 가지가 하나라도 있는가. false 면 '모르는 단어'"),
  head: BranchListSchema.describe("이 요소가 앞에 오는 합성어 = 오른쪽 가지"),
  tail: BranchListSchema.describe("이 요소가 뒤에 오는 합성어 = 왼쪽 가지"),
});

export const TREE_STATUS = ["single", "compound", "unverified"] as const;

export const TreeResponseSchema = z
  .object({
    input: z.string(),
    word: z.string().describe("정규화한 입력 (Regenschirm)"),
    wordKey: z.string().describe("이 단어 자신의 인덱스 키"),
    status: z
      .enum(TREE_STATUS)
      .describe("single=더 쪼갤 수 없음, compound=합성어 경계를 철자로 확인, unverified=분석기 결과가 철자와 안 맞아 쪼개지 않음"),
    links: z.array(z.string()).describe("요소 사이 경계마다 연결요소('' = 없음). 길이 = 요소 수 − 1"),
    analyzerParts: z.array(z.string()).optional().describe("unverified 일 때만: 분석기가 낸(거절한) 요소"),
    elements: z.array(TreeElementSchema).min(1),
  })
  .refine((r) => r.links.length === r.elements.length - 1, { message: "links 의 길이는 요소 수 − 1 이어야 해요." })
  .refine((r) => r.status === "compound" || r.elements.length === 1, { message: "compound 가 아니면 요소는 하나여야 해요." });

export const BranchesResponseSchema = BranchListSchema.extend({
  key: z.string(),
  side: z.enum(TREE_SIDES),
});

export const TreeHealthSchema = z.object({ ok: z.boolean(), index: z.boolean() });

// ───────────── 합성어의 순위(메인 화면 블록 클릭, GET /api/tree/rank?word=Kugelschreiber) ─────────────

export const RankQuerySchema = z.object({ word: letters(TREE_WORD_MESSAGE) });

export const RankSchema = z.object({
  side: z.enum(TREE_SIDES).describe("head = piece 뒤에 part 가 붙는 목록, tail = piece 앞에 part 가 붙는 목록"),
  piece: z.string().describe("이 목록의 주인 (Kugel). 3요소 이상이면 요소보다 긴 덩어리일 수 있다 (Arbeitslos)"),
  part: z.string().describe("이 단어에서 piece 를 뺀 나머지 (Schreiber)"),
  link: z.string(),
  source: z.enum(["wiktionary", "corpus", "morpholex"]),
  rank: z.number().int().positive().describe("목록에서 몇 번째로 흔한가 (1 = 가장 흔함)"),
  total: z.number().int().positive().describe("목록의 합성어 수"),
  zipf: z.number().describe("이 단어의 빈도 지수"),
  topZipf: z.number().describe("목록에서 가장 흔한 합성어의 빈도 지수"),
  top: z.array(z.object({ display: z.string(), zipf: z.number() })).describe("목록의 가장 흔한 몇 개"),
  exact: z.boolean().describe("piece 가 요소 자신인가 (false 면 요소를 품은 더 긴 덩어리)"),
});

export const RankResponseSchema = z.object({
  word: z.string(),
  wordKey: z.string(),
  status: z.enum(TREE_STATUS),
  known: z.boolean().describe("이 합성어가 트리 인덱스에 있는가"),
  zipf: z.number(),
  elements: z.array(
    z.object({
      text: z.string(),
      keys: z.array(z.string()),
      head: RankSchema.nullable(),
      tail: RankSchema.nullable(),
    }),
  ),
});

export type Rank = z.infer<typeof RankSchema>;
export type RankResponse = z.infer<typeof RankResponseSchema>;

export type TreeSide = (typeof TREE_SIDES)[number];
export type TreeStatus = (typeof TREE_STATUS)[number];
export type Branch = z.infer<typeof BranchSchema>;
export type BranchList = z.infer<typeof BranchListSchema>;
export type TreeElement = z.infer<typeof TreeElementSchema>;
export type TreeResponse = z.infer<typeof TreeResponseSchema>;
export type BranchesResponse = z.infer<typeof BranchesResponseSchema>;

/** /api/tree/health 의 응답 */
export interface TreeServiceStatus {
  /** 조회 서비스(Python)가 떠 있는가 */
  alive: boolean;
  /** 트리 인덱스(tree.sqlite)가 준비돼 있는가. alive 가 false 면 false */
  index: boolean;
}
