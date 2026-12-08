import { z } from "zod";

/**
 * 분해 판정 서비스(verify/verify_server.py, 포트 8003)의 응답과, 평가 결과 요약(verify/results/summary.json)의 모양.
 * 판정 = 입력한 낱말이 정말 합성어인가. 페이지가 낸 분해의 요소가 모두 실제 독일어 단어이고 마지막 요소(핵어)가 명사이면 ‘합성어 맞음’으로 본다.
 * 다만 형태 분석기가 한 덩어리로 읽는 낱말을 글자 통계로만 나눈 분해에는 낱말 전체 검사(짧은 요소가 우연히 단어처럼 잘린 것은 아닌가)를 더 한다 (verify/rule.py 의 whole_ok).
 * 낱말이 요소보다 흔한가를 보는 검사(frequent)도 코드에는 있지만 꺼 두었다(흔한 실제 합성어를 막는다).
 */

/** 분해의 요소 하나와, 그것을 실제 단어로 본 근거 */
export const VerdictElementSchema = z.object({
  text: z.string(), // 입력 철자에서 잘라 낸 요소
  lemma: z.string(),
  final: z.boolean(), // 마지막 요소(핵어)인가
  link: z.string(), // 이 요소 뒤의 연결요소 ('' = 없음)
  z: z.number(), // 후보 꼴 중 가장 높은 빈도 지수(zipf)
  z_form: z.string(),
  content_tag: z.string(), // 형태 분석기가 읽은 품사 (NN, VV(FIN), ADJ(D) …)
  content_form: z.string(), // 분석기가 안 꼴 (Schul → schule)
  prod: z.number(), // 이 요소가 구성요소로 들어간 다른 합성어 수
  head_tag: z.string(),
  real: z.boolean(), // 실제 단어로 보았는가
  why: z.enum(["analyzer", "compounds", "name", "corpus", ""]), // 그 근거
  head_ok: z.boolean(), // 핵어가 명사 꼴인가 (핵어가 아니면 true)
  short_weak: z.boolean().optional(), // 낱말 전체 검사(short)에 걸린 요소: 짧은데 다른 합성어에서 쓰인 적이 거의 없다
});

/** 입력한 낱말을 정답과 견준 것 (verify/gold_check.py). 사전 자료가 없으면 available: false. 아래는 참고로 요소 하나를 독립 사전에서 찾아본 결과 */
export const CheckElementSchema = z.object({
  text: z.string(),
  final: z.boolean(),
  link: z.string(),
  label: z.string(), // real(실제 단어) | nonword(사전에 없음) | notnoun(핵어인데 명사로 안 나옴) | uncertain(사전들의 의견이 갈림)
  via: z.string(), // 이 요소를 받은 사전: H Hunspell · W 독일어판 Wiktionary · D DErivBase · E 영어판 Wiktionary
  noun: z.string(), // 명사로 받은 사전 (핵어만)
});

/** 평가 낱말 목록(verify/data/eval_items.jsonl)에 있는 낱말의 정답 */
export const CheckItemSchema = z.object({
  cls: z.enum(["compound", "noncompound", "pseudo"]), // 실제 합성어 · 합성어가 아닌 낱말 · 평가용으로 만든 없는 말
  part: z.string(), // dev | test
  seg: z.array(z.string()), // 기준 분해 (영어판 Wiktionary). 합성어가 아니면 낱말 하나
  seen: z.boolean().optional(), // 페이지의 합성어 사전에 있던 낱말인가
});

/** 사람이 직접 라벨링한 정답. 있으면 자동 정답(item)보다 먼저 쓴다 — 합친 confusion matrix 와 같은 규칙 */
export const CheckHumanSchema = z.object({
  label: z.enum(["o", "x"]), // o = 합성어, x = 합성어 아님
  from: z.string(), // test | dev (첫 표본의 시험용 · 연습용) | sheet (두 번째 라벨링 시트)
});

export const CheckSchema = z.object({
  available: z.boolean(),
  reason: z.string().optional(),
  items: z.boolean().optional(), // 평가 낱말 목록을 읽을 수 있었는가
  item: CheckItemSchema.nullable().optional(), // 낱말이 정말 합성어인가의 자동 정답. 목록에 없으면 null
  human: CheckHumanSchema.nullable().optional(), // 사람이 라벨링한 정답. 없으면 null. item 도 human 도 없으면 정답을 모른다
  counted: z.boolean().optional(), // 화면의 주 결과(합친 confusion matrix)의 숫자에 들어 있는 낱말인가
  boundary: z.enum(["same", "finer", "coarser", "cross"]).nullable().optional(), // 페이지가 나눈 자리 vs 기준 분해 (실제 합성어이고 분해가 있을 때)
  split: z.enum(["pos", "neg", "unc"]).nullable().optional(), // 참고: 요소가 모두 사전에 있는 단어인가 (분해가 없으면 null)
  elements: z.array(CheckElementSchema).optional(),
  word_via: z.string().optional(), // 낱말 통째로 받는 사전
});

/** 글자 하나만 다른 말뭉치 낱말 (verify/typo.py). edit: 바꾸기 · 빼기 · 넣기 · 이웃한 두 글자 자리 바꾸기 */
const NearSchema = z.object({ form: z.string(), z: z.number(), edit: z.enum(["sub", "del", "ins", "swap"]) });

export const VerdictSchema = z.object({
  input: z.string(),
  word: z.string(),
  status: z.enum(["compound", "single", "unverified"]),
  /**
   * ok = 요소가 모두 실제 단어이고 핵어가 명사이며 낱말 전체 검사도 통과, bad = 분해는 나왔지만 그렇지 않음, none = 분해가 없음.
   * bad 의 까닭: proper(고유명사) · prefix(전철 파생어) · suffix(접미사 파생어) — 이 셋은 합성어 경계를 찾기 전에 먼저 본다 —,
   *   element(요소가 단어 아님) · head(핵어가 명사 아님) · short(짧은 요소가 다른 합성어에 쓰인 적이 없음) · frequent(낱말이 요소들보다 더 흔함. 지금은 꺼 두어서 나오지 않는다),
   *   typo(분해는 통과했지만 낱말이 말뭉치에 없고 글자 하나만 다른 낱말이 말뭉치에 있음: 오타로 보임. 나눌 자리 찾기로 나온 분해에만 건다),
   *   loan(사전의 어원란이 차용어라고 적음: 외래어. 분해가 없어도 붙는다) · syllable(나눈 자리가 사전의 음절 경계가 아니고, 음절 경계에서 다시 나눠도 통과하는 분해가 없음) — 사전 조회(6단계).
   * 화면은 이것을 "정말 합성어인가"로 읽는다: ok → 합성어 맞음, 그 밖은 까닭(reason)에 따라 합성어 아님 · 확인하지 못함 (game/Verdict.tsx 의 callOf)
   */
  verdict: z.enum(["ok", "bad", "none"]),
  reason: z.enum(["ok", "element", "head", "short", "frequent", "typo", "loan", "syllable", "proper", "prefix", "suffix", "unverified", "unknown", "simplex", "derived"]),
  is_noun: z.boolean(),
  word_zipf: z.number(),
  in_lexicon: z.boolean(),
  route: z.string().optional(), // 분해기가 나눌 자리를 찾은 길: lexicon(합성어 사전) | analyzer(형태 분석기) | stats(글자 통계) | scan(분해기가 못 찾아 직접 모든 자리를 시도해 찾음, 번역은 못 함). 분해가 없으면 ''
  parts_zipf: z.number().optional(), // 요소 빈도 지수의 평균 (꺼 둔 frequent 검사가 word_zipf 와 견주는 값)
  elements: z.array(VerdictElementSchema), // 페이지가 낸 분해
  attempt: z.array(VerdictElementSchema), // 분해하지 못했을 때 참고로 가장 그럴듯한 경계 하나로 나눠 본 것 (판정에는 쓰지 않는다)
  analyzer: z.array(z.string()),
  proper: z.boolean().optional(), // 분석기가 낱말 전체를 이름(고유명사)으로 아는가
  listed: z.boolean().optional(), // 합성어 사전이 합성어로 적어 두었는가 (첫 구성요소가 전철인 줄은 제외). 그러면 파생어 판정보다 사전을 따른다
  derivation: z.array(z.object({ kind: z.enum(["insep", "sep", "suffix"]), affix: z.string(), base: z.string() })).optional(), // 전철·접미사를 떼면 별도의 단어 한 개가 남는 경우들
  /** 낱말이 말뭉치에도 합성어 사전에도 없을 때, 글자 하나만 다른 말뭉치 낱말. inner = 낱말 안쪽의 편집, tail = 끝 글자를 빼거나 붙인 꼴 (infl = 어미만 다른 꼴, 곧 굴절형인가 — 굴절형은 오타로 보지 않는다) */
  near: z.object({ inner: NearSchema.nullable(), tail: NearSchema.extend({ infl: z.boolean().optional() }).nullable() }).nullable().optional(),
  /** 화면에 안내할 이웃 하나. 판정이 typo 이면 걸리게 한 이웃, 아니면 충분히 흔한 이웃(판정은 바꾸지 않는다. 굴절형인 끝 글자 이웃은 안내하지 않는다). tail = 끝 글자 이웃인가 */
  hint: NearSchema.extend({ tail: z.boolean() }).nullable().optional(),
  /** 사전 조회(6단계): 낱말이 독일어판 Wiktionary 표제어(또는 그 격 · 수 굴절형)일 때. loan = 어원란의 차용 표지(strict = 빌려 왔다고 직접 적음, from = 다른 언어에서 왔다고만 적음), syll = 음절 나눔(여럿일 수 있다) */
  wikt: z.object({ head: z.string(), loan: z.enum(["strict", "from", ""]), syll: z.array(z.array(z.string())) }).nullable().optional(),
  /** 나눈 자리가 사전의 음절 경계와 어긋나서 음절 경계에서 다시 나눈 분해인가, 그리고 처음 분해 */
  resplit: z.boolean().optional(),
  first_split: z.string().optional(),
  check: CheckSchema.optional(),
});

export type VerdictElement = z.infer<typeof VerdictElementSchema>;
export type Verdict = z.infer<typeof VerdictSchema>;

export const VerifyQuerySchema = z.object({
  word: z
    .string()
    .trim()
    .regex(/^[A-Za-zÄÖÜäöüß-]{2,40}$/, "독일어 단어 하나만 입력해 주세요. (알파벳·ä ö ü ß, 2~40자)"),
});

export const VerifyHealthSchema = z.object({ ok: z.boolean(), lexicon: z.boolean() });

// ───────── 평가 결과 요약 ─────────

const num = z.number().nullable();
const MetricsSchema = z.object({ precision: num, recall: num, specificity: num, f1: num, mcc: num });
const IntervalSchema = z.tuple([num, num]);

const CountsSchema = z.object({
  n: z.number(),
  tp: z.number(),
  fp: z.number(),
  fn: z.number(),
  tn: z.number(),
  metrics: MetricsSchema,
});

/** 2×2 한 장. id: B = 입력한 낱말이 정말 합성어인가 (주 지표), A = 분해의 요소가 모두 사전에 있는 단어인가 (참고), E = 요소 하나씩 (참고) */
export const EvalMatrixSchema = CountsSchema.extend({
  id: z.enum(["A", "E", "B"]),
  subset: z.enum(["unseen", "all", "seen"]),
  cond: z.enum(["on", "off"]),
  primary: z.boolean().optional(),
  excluded: z.number().optional(), // 정답이 불확실해서 뺀 수
  ci: z.object({ precision: IntervalSchema, recall: IntervalSchema, specificity: IntervalSchema, f1: IntervalSchema, mcc: IntervalSchema }).optional(),
});

// ───────── 사람이 라벨링한 표본으로 잰 결과 (verify/results/manual_eval.json) ─────────

/** 비율 하나와 95% 구간 (Wilson). k/n 이 value */
const RatioSchema = z.object({ value: num, lo: z.number(), hi: z.number(), k: z.number(), n: z.number() });
const WeightedRatioSchema = z.object({ value: z.number(), lo: z.number(), hi: z.number() });
/** 화면의 판정 셋별 낱말 수: yes = 합성어 맞음, no = 합성어 아님, unsure = 확인하지 못함 */
const ScreenCallsSchema = z.object({ yes: z.number(), no: z.number(), unsure: z.number() });

const ManualPartSchema = z.object({
  n: z.number(),
  tp: z.number(),
  fp: z.number(),
  fn: z.number(),
  tn: z.number(),
  precision: RatioSchema,
  recall: RatioSchema,
  specificity: RatioSchema,
  /** 사람이 o 라고 한 낱말(o)과 x 라고 한 낱말(x)이 각각 받은 판정 */
  calls: z.object({ o: ScreenCallsSchema, x: ScreenCallsSchema }),
  /** 표본을 뽑은 층 (Wiktionary 의 구분은 층 이름일 뿐 정답이 아니다) */
  strata: z.array(z.object({ name: z.string(), n: z.number(), o: z.number(), o_ok: z.number(), x: z.number(), x_ok: z.number() })),
  /** 층의 모집단 크기로 가중한 추정 (시험용만) */
  weighted: z.object({ prec: WeightedRatioSchema, rec: WeightedRatioSchema, spec: WeightedRatioSchema }).optional(),
  examples: z
    .object({
      fp: z.array(z.object({ word: z.string(), split: z.string(), stratum: z.string() })),
      fn: z.array(z.object({ word: z.string(), call: z.string(), reason: z.string(), split: z.string() })),
    })
    .optional(),
  /** 놓친 합성어의 까닭: call none = 분해가 나오지 않음, bad = 분해는 나왔지만 판정이 막음 */
  fn_reasons: z.array(z.object({ call: z.string(), reason: z.string(), n: z.number() })).optional(),
});

/** 보정 결과: 큰 평가의 낱말을 (자동 정답 × 페이지 판정) 네 칸으로 나눠 칸마다 사람이 합성어라 한 비율 p 를 재고, 칸 크기에 곱해 사람 정답으로 다시 센 것 */
const CalibratedSchema = z.object({
  ready: z.literal(true),
  pseudo: z.object({ pos: z.number(), neg: z.number() }), // 일부러 만든 없는 말: 사람도 합성어가 아니라고 가정
  cells: z.array(z.object({ name: z.string(), N: z.number(), n: z.number(), k: z.number(), p: z.number(), lo: z.number(), hi: z.number(), census: z.boolean() })),
  counts: z.object({ tp: z.number(), fp: z.number(), fn: z.number(), tn: z.number() }), // 사람 정답으로 다시 센 기댓값
  metrics: z.object({ precision: WeightedRatioSchema, recall: WeightedRatioSchema, specificity: WeightedRatioSchema, specificity_real: WeightedRatioSchema }),
});

/** 합친 목록의 한 칸에 든 낱말들. src: human = 사람 라벨이 정답, auto = 자동 정답, pseudo = 평가용으로 철자를 바꿔 만든 없는 말 */
const PooledListSchema = z.object({
  total: z.number(), // 이 묶음의 전체 낱말 수 (items 는 그 전부이거나 무작위로 뽑은 일부)
  items: z.array(z.object({ word: z.string(), split: z.string(), reason: z.string(), src: z.enum(["human", "auto", "pseudo"]) })),
});

/** 합친 결과: 큰 자동 평가의 낱말에 사람 라벨을 겹쳐 쓰고(두 목록에 모두 있으면 사람 라벨이 정답), 자동 평가 목록에 없는 사람 라벨 낱말을 더해서 한 confusion matrix 로 센 것 */
const PooledSchema = z.object({
  n: z.number(),
  tp: z.number(),
  fp: z.number(),
  fn: z.number(),
  tn: z.number(),
  precision: RatioSchema,
  recall: RatioSchema,
  specificity: RatioSchema,
  specificity_real: RatioSchema, // 일부러 만든 없는 말을 빼고 실제 낱말만 본 특이도
  n_auto: z.number(), // 자동 평가에서 온 낱말 (없는 말 포함)
  n_pseudo: z.number(), // 그중 일부러 만든 없는 말
  n_pseudo_fp: z.number().optional(), // 없는 말 중 ‘합성어 맞음’을 받은 것 (FP 칸에 들어 있다)
  n_extra: z.number(), // 사람 표본에서 더한, 자동 평가 목록에 없던 낱말
  n_overridden: z.number(), // 자동 정답 대신 사람 라벨을 쓴 낱말
  n_flipped: z.number(), // 그중 정답이 뒤집힌 낱말
  n_sheet: z.number(), // 두 번째 라벨링 시트에서 온 라벨 수
  /** 놓친 합성어(FN)의 까닭별 수 */
  fn_reasons: z.array(z.object({ reason: z.string(), n: z.number() })).optional(),
  /** 칸별 낱말 (화면에서 눌러 다시 점검하는 용도). fp 와 fn_blocked 는 전부, 나머지는 무작위로 일부. 전체는 verify/results/pooled_cells.csv */
  words: z
    .object({ fp: PooledListSchema, fn_blocked: PooledListSchema, fn_nosplit: PooledListSchema, tp: PooledListSchema, tn: PooledListSchema })
    .optional(),
});

export const ManualSchema = z.object({
  generated: z.string(),
  /** 채점 뒤에 사용자가 정한 라벨 수정 (원본 라벨 파일은 그대로 두고 겹쳐 쓴다) */
  corrections: z.array(z.object({ word: z.string(), from: z.string(), to: z.string() })),
  skipped: z.record(z.string(), z.number()), // 채점에서 뺀 낱말 (모르겠음 · 빈칸): "test:?" → 개수
  test: ManualPartSchema, // 주 결과: 규칙을 정한 뒤 한 번만 쓰는 묶음
  dev: ManualPartSchema, // 참고: 규칙을 다듬을 때 쓴 묶음
  /** 자동 정답과 사람 라벨을 한 목록으로 합쳐 센 결과 (주 결과) */
  pooled: PooledSchema.optional(),
  /** 참고: 사람 라벨로 자동 정답을 보정해 모든 낱말에 넓혀 본 추정 (평가 스크립트의 calibrate.py, 커밋 fa22087). 칸마다 사람 라벨이 모자라면 없다 */
  calibrated: CalibratedSchema.optional(),
  /** 사람 라벨과 자동 정답(평가 낱말 목록)이 둘 다 있는 낱말에서 두 정답이 얼마나 같은가. cells 의 이름: 자동 정답(compound | noncompound)_사람 라벨(o | x) */
  bridge: z
    .object({
      n: z.number(),
      agree: z.number(),
      cells: z.object({ compound_o: z.number(), compound_x: z.number(), noncompound_o: z.number(), noncompound_x: z.number() }),
    })
    .optional(),
});
export type Manual = z.infer<typeof ManualSchema>;

const NamedCountsSchema = CountsSchema.extend({ name: z.string() });
const ExampleSchema = z.object({ word: z.string(), cls: z.string(), split: z.string(), gold: z.string(), evidence: z.string(), reason: z.string() });
const VerdictCountsSchema = z.object({ ok: z.number(), bad: z.number(), none: z.number() });
const ReasonCountsSchema = z.record(z.string(), z.number());
const ClassCountsSchema = z.object({ compound: z.number(), noncompound: z.number(), pseudo: z.number() });

const Stage3ExampleSchema = z.object({ word: z.string(), cls: z.string(), split: z.string(), reason: z.string(), detail: z.string() });

/**
 * 같은 낱말에서 두 판정을 견준 것(평가 스크립트 run_eval.py 의 paired, 커밋 fa22087). 지표별 차이(delta)와 95% 구간 말고도 판정이 갈린 낱말 수(differ · only_a_right · only_b_right)가 같은 객체에 들어 있다.
 * 처음엔 지표만 있는 record 로 읽었다가, 이 숫자 키 때문에 평가 요약 전체가 검증에서 떨어져 패널이 404 를 냈다 — 알려진 키만 읽고 나머지는 버린다.
 */
const DeltaSchema = z.object({ delta: num, ci: IntervalSchema });
const PairedSchema = z.object({ precision: DeltaSchema, recall: DeltaSchema, specificity: DeltaSchema, f1: DeltaSchema, mcc: DeltaSchema });

/** 파생어·고유명사 검사(3단계)를 넣기 전과 뒤를 같은 낱말에서 견준 것 (행렬 B, 처음 보는 낱말). before = 2단계 판정, after = 모두 켠 것(지금의 판정) */
const Stage3Schema = z.object({
  before: CountsSchema,
  after: CountsSchema,
  diff: PairedSchema,
  /** 검사를 하나씩만 켠 판정 (proper · prefix_insep · prefix · suffix) 과 모두 켠 판정 (all). diff = 그 판정 − 2단계, moved = 2단계는 통과시켰지만 이 판정이 막는 낱말 */
  only: z.record(z.string(), CountsSchema.extend({ diff: PairedSchema, moved: ClassCountsSchema })),
  flagged: z.record(z.string(), ClassCountsSchema), // proper · prefix · suffix 가 '합성어 아님'으로 정한 낱말 (2단계 판정과 무관)
  kept_by_lexicon: ClassCountsSchema, // 합성어 사전을 따라 파생어 판정을 면한 낱말 (입력 전체)
  examples: z.object({ fixed: z.array(Stage3ExampleSchema), lost: z.array(Stage3ExampleSchema), lost_all: z.array(Stage3ExampleSchema) }),
});

/** 낱말 전체 검사(2단계)를 넣기 전과 뒤를 같은 낱말에서 견준 것 (행렬 B, 처음 보는 낱말) */
const Stage2Schema = z.object({
  before: CountsSchema, // 넣기 전: 요소 검사만
  after: CountsSchema, // 넣은 뒤: 지금의 판정
  diff: z.record(z.string(), z.object({ delta: num, ci: IntervalSchema })), // 지표별 뒤 − 전과 95% 구간
  moved: z.object({ short: ClassCountsSchema, frequent: ClassCountsSchema }), // short = 지금 판정이 짧은 요소 검사로 막은 낱말, frequent = 꺼 둔 낱말 빈도 검사를 켜면 더 막힐 낱말. 입력 부류별
  plus: CountsSchema.optional(), // 꺼 둔 낱말 빈도 검사까지 켠 판정
  plus_diff: z.object({ differ: z.number(), mcc: z.object({ delta: num, ci: IntervalSchema }) }).optional(), // 켠 것 − 지금, 같은 낱말에서 견준 MCC 차이
  only: z.object({ short: CountsSchema, frequent: CountsSchema }), // 검사를 하나씩만 켰을 때
});

export const EvalSummarySchema = z.object({
  generated: z.string(),
  rule: z.object({ name: z.string(), selected_on_dev: z.string() }),
  data: z.object({
    items: z.record(z.string(), z.object({ dev: z.number(), test: z.number() })),
    unseen_compounds: z.object({ dev: z.number(), test: z.number() }),
  }),
  matrices: z.array(EvalMatrixSchema),
  /** 사람이 라벨링한 표본으로 잰 결과. summary.json 에는 없고 readEvalSummary 가 manual_eval.json 을 읽어 붙인다 */
  manual: ManualSchema.optional(),
  baselines: z.object({ A: z.array(NamedCountsSchema), B: z.array(NamedCountsSchema) }),
  /** 페이지의 판정 − 다른 도구 (행렬 B, 처음 보는 낱말): 같은 낱말에서 견준 MCC 차이와 95% 구간 */
  versus: z.record(z.string(), z.object({ mcc: z.object({ delta: num, ci: IntervalSchema }) })).optional(),
  cross: z.object({ compound: VerdictCountsSchema, noncompound: VerdictCountsSchema, pseudo: VerdictCountsSchema }),
  /** 입력 부류별로 판정의 까닭(reason)이 몇 건씩 나왔나 (처음 보는 낱말). 화면의 판정 셋이 얼마나 맞았는지 여기서 센다 */
  reasons: z.object({ compound: ReasonCountsSchema, noncompound: ReasonCountsSchema, pseudo: ReasonCountsSchema }),
  /** 실제 합성어가 ‘합성어 맞음’을 받지 못한 까닭: 분해기가 경계를 못 찾음(split) / 판정이 막음(judge) */
  misses: z.object({ split: z.number(), judge: z.number(), whole: z.number().optional() }),
  /** 낱말 전체 검사를 넣기 전과 뒤. test = 보고용, dev = 조건과 문턱값을 고른 묶음 */
  stage2: z.object({ rule: z.string(), test: Stage2Schema, dev: Stage2Schema }).optional(),
  /** 파생어·고유명사 검사(3단계)를 넣기 전과 뒤. test = 보고용, dev = 규칙을 만들며 본 묶음 */
  stage3: z.object({ params: z.record(z.string(), z.unknown()), test: Stage3Schema, dev: Stage3Schema }).optional(),
  /** 실제 합성어에서 페이지의 경계 vs 영어판 Wiktionary 의 경계 (판정별). boundary = 합성어 사전에 없는 입력, boundary_all = 전체 입력 */
  boundary: z.object({ ok: z.record(z.string(), z.number()), bad: z.record(z.string(), z.number()) }),
  boundary_all: z.object({ ok: z.record(z.string(), z.number()), bad: z.record(z.string(), z.number()) }).optional(),
  sensitivity: z.array(NamedCountsSchema),
  /**
   * b_fp · b_fn = 주 지표(행렬 B)의 틀린 예: 합성어가 아닌데 통과 / 실제 합성어인데 놓침.
   * plain_ok_named = 누가 봐도 합성어가 아닌데 통과한 낱말 (요약 문장의 예). fp · fn = 참고 행렬 A 의 틀린 예.
   * whole_cut · whole_lost = 낱말 전체 검사가 새로 거른 비합성어 / 잘못 막은 실제 합성어. plain_cut_named = 누가 봐도 합성어가 아닌 낱말 중 이제 걸러지는 것.
   */
  examples: z.object({
    fp: z.array(ExampleSchema),
    fn: z.array(ExampleSchema),
    noncompound_ok: z.array(ExampleSchema).optional(),
    b_fp: z.array(ExampleSchema),
    b_fn: z.array(ExampleSchema),
    plain_ok_named: z.array(ExampleSchema),
    whole_cut: z.array(ExampleSchema).optional(),
    whole_lost: z.array(ExampleSchema).optional(),
    plain_cut_named: z.array(ExampleSchema).optional(),
  }),
});

export type EvalMatrix = z.infer<typeof EvalMatrixSchema>;
export type EvalSummary = z.infer<typeof EvalSummarySchema>;
export type EvalMetricKey = keyof z.infer<typeof MetricsSchema>;
