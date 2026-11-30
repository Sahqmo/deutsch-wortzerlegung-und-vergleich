import { z } from "zod";

export const ORIGINS = ["native", "sino", "loan", "calque", "unknown"] as const;
export const EVIDENCE_STRENGTHS = ["direct", "pivot", "form"] as const;
// "ja" 는 타입에만 남겨 둔다(저장된 결과·테스트 자료를 읽을 수 있게). 분석 서비스는 지금 en, ko 만 만든다(nlp/pipeline.py 의 LANGS).
export const LANGS = ["en", "ko", "ja"] as const;

export const MorphemeSchema = z.object({
  surface: z.string().describe("표면형. 예: schreib, 볼, 出発"),
  lemma: z
    .string()
    .describe("기본형(사전형). 독일어 동사 어근은 부정형으로 복원. 예: schreib → schreiben. 한자어는 한자 표기. 접사는 -er 처럼 하이픈 표기"),
  gloss: z.string().describe("짧은 뜻풀이. 영어(ball, write). 문법 접미사 표지(명사화 등)는 한국어"),
  role: z.enum(["root", "prefix", "suffix"]),
  origin: z
    .enum(ORIGINS)
    .describe(
      "native=그 언어의 고유 어휘이거나 완전히 동화된 어휘(영어의 depart, pen 포함), sino=한국어·일본어 한자어, loan=지금도 외래어로 인식되는 차용어(한국어 외래어, 일본어 가타카나어), calque=번역 차용, unknown=불확실",
    ),
});

export const DecompositionSchema = z.object({
  word: z.string().describe("분해 대상 전체 단어 또는 구"),
  kind: z.enum(["compound", "derived", "simplex", "phrase"]),
  morphemes: z.array(MorphemeSchema),
  linking: z.array(z.string()).describe("독일어 연결요소(예: s, n, en, es). 없으면 빈 배열. 다른 언어는 항상 빈 배열"),
});

export const AlignmentGroupSchema = z.object({
  de: z.array(z.number().int()).describe("독일어 morphemes 인덱스. 대응어에만 있는 요소(added)면 빈 배열"),
  target: z.array(z.number().int()).describe("대응어 morphemes 인덱스. 독일어에만 있는 요소(missing)면 빈 배열"),
  relation: z.enum(["same", "related", "added", "missing"]),
  note: z.string().describe("한국어 한 줄 설명"),
  basis: z
    .enum(["evidence", "position"])
    .optional()
    .describe("짝의 근거. position=번역 근거 없이 자리(핵심어/수식어)만 보고 짝지은 추정, evidence 또는 없음=번역·사전 증거"),
  strength: z
    .enum(EVIDENCE_STRENGTHS)
    .optional()
    .describe(
      "번역 근거의 강도. direct=독일어↔대응어 직접 번역 후보에 서로가 있음, pivot=영어 번역 후보만 겹침, form=철자가 비슷한 번역 후보만. 없으면 direct 로 본다(이전 데이터·접미사 뜻풀이 표)",
    ),
});

const TargetBaseSchema = z.object({
  lang: z.enum(LANGS),
  found: z.boolean().describe("대응어가 하나라도 적절히 존재하는가"),
  label: z.string().optional().describe("이 분석의 경계 표기. 예: 냉 | 장고"),
  decomposition: DecompositionSchema,
  alignment: z.array(AlignmentGroupSchema),
  confidence: z.enum(["high", "medium", "low"]),
  comment: z.string().describe("재미 요소가 되는 한국어 한두 문장 코멘트"),
});

/** 여러 후보 분석 중 무엇이 선택됐는지 (선택은 점수 공식이 있는 select.ts 가 한다) */
export const SelectionSchema = z.object({
  label: z.string().describe("선택된 분석의 경계 표기"),
  isDefault: z.boolean().describe("기본 분석이 그대로 선택됐는가"),
  defaultLabel: z.string(),
  defaultTotal: z.number().describe("기본 분석의 총점"),
  options: z.array(
    z.object({
      label: z.string(),
      total: z.number(),
      chosen: z.boolean(),
      excluded: z.boolean().optional().describe("쪼개지 않은 한 덩어리라서 선택에서 제외된 후보"),
    }),
  ),
});

export const TargetResultSchema = TargetBaseSchema.extend({
  /** 분석 서비스가 만든 다른 분석 후보(한자어의 경계 조합 등). 선택 뒤에는 비워진다 */
  candidates: z.array(TargetBaseSchema).optional(),
  selection: SelectionSchema.optional(),
});

export const AnalysisSchema = z.object({
  input: z.string(),
  isGermanWord: z.boolean().describe("입력이 실제 독일어 단어(또는 그럴듯한 합성어)인가"),
  isNoun: z.boolean().optional().describe("명사인가. false 면 진단하지 않는다(메인 화면은 명사만). 없으면 명사로 본다"),
  de: DecompositionSchema,
  targets: z.array(TargetResultSchema).describe("en, ko 순서로 2개 (일본어는 일단 뺐다)"),
});

export type Morpheme = z.infer<typeof MorphemeSchema>;
export type Decomposition = z.infer<typeof DecompositionSchema>;
export type AlignmentGroup = z.infer<typeof AlignmentGroupSchema>;
export type TargetResult = z.infer<typeof TargetResultSchema>;
export type TargetBase = z.infer<typeof TargetBaseSchema>;
export type Selection = z.infer<typeof SelectionSchema>;
export type Analysis = z.infer<typeof AnalysisSchema>;
export type Lang = (typeof LANGS)[number];
export type Origin = (typeof ORIGINS)[number];
export type Role = Morpheme["role"];

export type EvidenceStrength = (typeof EVIDENCE_STRENGTHS)[number];

/** 구조·의미 점수를 이루는 하위 항목 (공식과 배점은 score.ts) */
export type ScorePartKey = "kind" | "units" | "headSlot" | "suffix" | "order" | "headMeaning" | "modifierMeaning";

export interface ScorePart {
  key: ScorePartKey;
  axis: "structure" | "meaning";
  /** 0~100. 이 단어에 해당하지 않는 항목(예: 짝이 하나뿐이라 순서를 따질 수 없음)은 null */
  value: number | null;
  /** 총점 100점 중 이 항목의 배점. 해당 없는 항목의 배점은 같은 축의 다른 항목에 비율대로 나눠 준다(해당 없으면 0) */
  max: number;
}

export interface ScoreBreakdown {
  lang: Lang;
  found: boolean;
  /** 구조 하위 항목의 가중 평균 (0~100) */
  structure: number;
  /** 의미 하위 항목의 가중 평균 (0~100) */
  meaning: number;
  /** 하위 항목별 점수. 대응어가 없으면 빈 배열 */
  parts: ScorePart[];
  /** 참고 지표(토박이력). 총점에는 들어가지 않는다 */
  origin: number;
  /** 구조와 의미의 가중합 */
  total: number;
  /** 누락된 요소를 added/missing 으로 채워 넣은, 실제 점수 계산에 쓰인 정렬 */
  groups: AlignmentGroup[];
  /** 구조 점수를 조정한 이유 (예: 파츠 수가 달라서 조금 깎음). 조정이 없으면 빈 배열 */
  structureNotes: string[];
  /** 의미 점수에서 뺀 짝이 있을 때의 이유 (번역 근거 없이 자리로만 짝지음). 없으면 빈 배열 */
  meaningNotes: string[];
}

export interface AnalyzeResponse {
  analysis: Analysis;
  scores: ScoreBreakdown[];
  source: "demo" | "live";
}
