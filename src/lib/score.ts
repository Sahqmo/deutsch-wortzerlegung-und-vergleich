import type {
  AlignmentGroup,
  Analysis,
  Decomposition,
  EvidenceStrength,
  Morpheme,
  Origin,
  ScoreBreakdown,
  ScorePart,
  ScorePartKey,
  TargetResult,
} from "./schema";

const ORIGIN_SCORE: Record<Origin, number> = {
  native: 1,
  calque: 1,
  sino: 0.9, // 한자어는 외래어(loan)와 달리 그 언어 안에서 조어력이 있는 일반 어휘라 거의 토박이로 본다
  unknown: 0.5,
  loan: 0.3,
};

/**
 * 총점 100점의 배점. 구조 50 + 의미 50 이고, 토박이력(origin)은 유사도가 아니라 대응어가 외래어인지를 나타내는 속성이라
 * 계산해서 보여주되 총점에는 넣지 않는다. 배점은 아직 평가 데이터로 검증하지 않은 값이다.
 *
 * 구조 (짜임이 닮았는가)
 * - kind      짜임 종류: 합성어↔합성어처럼 단어를 만든 방식이 같은가
 * - units     요소 대응: 독일어 요소 하나가 대응어 요소 하나와 1:1 로 짝지어지는가 (통째로 합쳐지거나 남는 요소가 있으면 낮음)
 * - headSlot  핵심어 자리: 독일어 핵심어(마지막 어근)가 대응어의 핵심어와 짝인가
 * - suffix    접사 평행: 독일어의 파생 접미사(-er)에 대응어도 접미사(사)로 답하는가 — 독일어에 접미사가 있을 때만
 * - order     순서: 짝지어진 요소들이 같은 순서인가 — 짝이 둘 이상일 때만
 * 의미 (요소의 뜻이 닮았는가)
 * - headMeaning      핵심어의 뜻이 대응어의 짝과 같은가
 * - modifierMeaning  수식어(핵심어 앞 요소)들의 뜻이 같은가 — 수식어가 있을 때만
 *
 * 해당하지 않는 항목(null)의 배점은 같은 축의 다른 항목에 비율대로 나눠 준다. 짝이 하나뿐인 단어가 순서 점수를 공짜로 받지 않게 하려는 것이다.
 */
export const PART_WEIGHTS: Record<ScorePartKey, number> = {
  kind: 10,
  units: 20,
  headSlot: 10,
  suffix: 5,
  order: 5,
  headMeaning: 30,
  modifierMeaning: 20,
};
const AXIS_OF: Record<ScorePartKey, ScorePart["axis"]> = {
  kind: "structure",
  units: "structure",
  headSlot: "structure",
  suffix: "structure",
  order: "structure",
  headMeaning: "meaning",
  modifierMeaning: "meaning",
};
const AXIS_POINTS = { structure: 50, meaning: 50 };

const RELATION_SCORE = { same: 1, related: 0.5, added: 0, missing: 0 } as const;

/** 근거 강도별 의미 점수 배율. 직접 번역에서 확인된 짝이 가장 믿을 만하고, 영어를 거쳐서만·철자로만 확인된 짝은 덜 센다 */
export const STRENGTH_FACTOR: Record<EvidenceStrength, number> = { direct: 1, pivot: 0.85, form: 0.6 };

/**
 * 짜임 종류 일치도 (대칭). 같은 종류는 1. 합성어↔구는 둘 다 요소를 쌓은 말이라 높게,
 * 단일어는 쌓은 말이 아니라서 합성어와는 0, 파생어(어근 하나 + 접사)와는 조금 준다.
 */
const KIND_MATCH: Record<string, number> = {
  "compound|phrase": 0.8,
  "compound|derived": 0.5,
  "derived|phrase": 0.4,
  "derived|simplex": 0.3,
  "compound|simplex": 0,
  "phrase|simplex": 0,
};
function kindMatch(a: Decomposition["kind"], b: Decomposition["kind"]): number {
  if (a === b) return 1;
  return KIND_MATCH[[a, b].sort().join("|")] ?? 0;
}

/** 번역 근거 없이 자리(핵심어/수식어)만 보고 짝지은 그룹인가. 의미가 닮았다는 증거가 없으므로 의미 점수에 넣지 않는다 */
export const isGuess = (g: AlignmentGroup) => g.basis === "position" && g.de.length > 0 && g.target.length > 0;

const round = (n: number) => Math.round(n * 10) / 10;
const LANG_NAME = { en: "영어", ko: "한국어", ja: "일본어" } as const;
const KIND_NAME = { compound: "합성어", derived: "파생어", simplex: "단일어", phrase: "구" } as const;
const STRENGTH_NAME: Record<Exclude<EvidenceStrength, "direct">, string> = {
  pivot: "영어 번역을 거쳐서만",
  form: "철자가 비슷한 번역 후보로만",
};

/** 요소(단위)인가: 어근과 접두사. 접미사는 파생 표지라 요소로 세지 않는다 */
const isUnit = (m: Morpheme | undefined) => m !== undefined && m.role !== "suffix";

/**
 * 구조 점수 계산용 "단위 수": 어근과 접두사만 센다(접미사는 파생 표지라 제외).
 * 비어 있지 않은데 단위가 0이면 1로 본다.
 */
function unitCount(morphemes: Morpheme[], indices: number[]): number {
  if (indices.length === 0) return 0;
  const n = indices.filter((i) => isUnit(morphemes[i])).length;
  return Math.max(n, 1);
}

/** 핵심어 = 마지막 어근 (독일어·영어·한국어 합성어는 모두 오른쪽이 핵심어). 어근이 없으면 마지막 요소, 그것도 없으면 마지막 형태소 */
function headIndex(morphemes: Morpheme[]): number {
  for (let i = morphemes.length - 1; i >= 0; i--) if (morphemes[i].role === "root") return i;
  for (let i = morphemes.length - 1; i >= 0; i--) if (isUnit(morphemes[i])) return i;
  return morphemes.length - 1;
}

/**
 * LLM이 만든 정렬을 정리한다: 범위를 벗어난 인덱스 제거, 중복 배정 제거,
 * 어느 그룹에도 안 들어간 요소는 missing(독일어 쪽) / added(대응어 쪽) 그룹으로 보충.
 */
export function normalizeAlignment(
  de: Decomposition,
  target: TargetResult,
): AlignmentGroup[] {
  const nDe = de.morphemes.length;
  const nT = target.decomposition.morphemes.length;
  const usedDe = new Set<number>();
  const usedT = new Set<number>();
  const groups: AlignmentGroup[] = [];

  for (const g of target.alignment) {
    const d = [...new Set(g.de)].filter((i) => i >= 0 && i < nDe && !usedDe.has(i));
    const t = [...new Set(g.target)].filter((i) => i >= 0 && i < nT && !usedT.has(i));
    if (d.length === 0 && t.length === 0) continue;
    d.forEach((i) => usedDe.add(i));
    t.forEach((i) => usedT.add(i));
    // 관계 표기가 실제 인덱스와 어긋나면 인덱스를 따른다.
    const relation =
      d.length === 0 ? "added" : t.length === 0 ? "missing" : g.relation === "added" || g.relation === "missing" ? "related" : g.relation;
    const paired = d.length > 0 && t.length > 0;
    groups.push({
      de: d,
      target: t,
      relation,
      note: g.note,
      ...(g.basis === "position" && paired ? { basis: g.basis } : {}),
      ...(g.strength && paired ? { strength: g.strength } : {}),
    });
  }

  for (let i = 0; i < nDe; i++) {
    if (!usedDe.has(i)) {
      groups.push({ de: [i], target: [], relation: "missing", note: "대응어에 대응하는 요소가 없음" });
    }
  }
  for (let i = 0; i < nT; i++) {
    if (!usedT.has(i)) {
      groups.push({ de: [], target: [i], relation: "added", note: "독일어에는 없는 요소" });
    }
  }
  return groups;
}

/** 정렬된 그룹들이 독일어 순서를 유지하는 정도 (0~1). 쌍 단위 역전 비율. 짝이 둘 미만이면 따질 수 없어서 null */
function orderScore(groups: AlignmentGroup[]): number | null {
  const aligned = groups
    .filter((g) => g.de.length > 0 && g.target.length > 0)
    .map((g) => ({ de: Math.min(...g.de), t: Math.min(...g.target) }))
    .sort((a, b) => a.de - b.de);
  if (aligned.length < 2) return null;
  let pairs = 0;
  let inversions = 0;
  for (let i = 0; i < aligned.length; i++) {
    for (let j = i + 1; j < aligned.length; j++) {
      pairs++;
      if (aligned[i].t > aligned[j].t) inversions++;
    }
  }
  return 1 - inversions / pairs;
}

/** 하위 항목(0~1 또는 null)을 축별 가중 평균(0~100)과 배점이 붙은 parts 로 만든다 */
function combine(raw: Record<ScorePartKey, number | null>): { parts: ScorePart[]; structure: number; meaning: number } {
  const keys = Object.keys(PART_WEIGHTS) as ScorePartKey[];
  const axisSum = { structure: 0, meaning: 0 };
  const axisWeight = { structure: 0, meaning: 0 };
  for (const k of keys) {
    const v = raw[k];
    if (v === null) continue;
    axisSum[AXIS_OF[k]] += PART_WEIGHTS[k] * v;
    axisWeight[AXIS_OF[k]] += PART_WEIGHTS[k];
  }
  const avg = (axis: ScorePart["axis"]) => (axisWeight[axis] === 0 ? 0 : (100 * axisSum[axis]) / axisWeight[axis]);
  const parts = keys.map((k): ScorePart => {
    const v = raw[k];
    const axis = AXIS_OF[k];
    const max = v === null || axisWeight[axis] === 0 ? 0 : (AXIS_POINTS[axis] * PART_WEIGHTS[k]) / axisWeight[axis];
    return { key: k, axis, value: v === null ? null : round(100 * v), max: round(max) };
  });
  return { parts, structure: avg("structure"), meaning: avg("meaning") };
}

export function scoreTarget(de: Decomposition, target: TargetResult): ScoreBreakdown {
  const groups = normalizeAlignment(de, target);
  const empty: ScoreBreakdown = {
    lang: target.lang,
    found: target.found,
    structure: 0,
    meaning: 0,
    parts: [],
    origin: 0,
    total: 0,
    groups,
    structureNotes: [],
    meaningNotes: [],
  };
  if (!target.found || groups.length === 0) return empty;

  const dm = de.morphemes;
  const tm = target.decomposition.morphemes;
  const names = (ms: Morpheme[], idx: number[]) => idx.map((i) => ms[i]?.surface ?? "").join(" + ");
  const lang = LANG_NAME[target.lang];
  const paired = groups.filter((g) => g.de.length > 0 && g.target.length > 0);
  const groupOf = (i: number) => groups.find((g) => g.de.includes(i));

  // 독일어 요소(어근·접두사). 모두 접미사인 이상한 분해면 형태소 전체를 요소로 본다
  let deUnits = dm.map((_, i) => i).filter((i) => isUnit(dm[i]));
  if (deUnits.length === 0) deUnits = dm.map((_, i) => i);
  const deHead = headIndex(dm);
  const tHead = headIndex(tm);
  const modifiers = deUnits.filter((i) => i !== deHead);

  // ── 구조 ──
  // 요소 대응: 독일어 요소마다 1:1 이면 1, 통째로 합쳐지거나(2:1) 나뉘면(1:2) 단위 수 비율의 절반, 짝이 없으면 0.
  // 독일어에 없이 대응어에만 더 붙은 요소(added, 접미사 제외)도 분모에 넣는다.
  const unitCredit = (i: number) => {
    const g = groupOf(i);
    if (!g || g.target.length === 0) return 0;
    const a = unitCount(dm, g.de);
    const b = unitCount(tm, g.target);
    return a === 1 && b === 1 ? 1 : (0.5 * Math.min(a, b)) / Math.max(a, b);
  };
  const addedUnits = groups.filter((g) => g.de.length === 0).reduce((n, g) => n + g.target.filter((i) => isUnit(tm[i])).length, 0);
  const units = deUnits.reduce((s, i) => s + unitCredit(i), 0) / (deUnits.length + addedUnits);

  // 핵심어 자리: 독일어 핵심어의 짝에 대응어 핵심어가 들어 있으면 1, 다른 독일어 요소와 통째로 합쳐진 짝이면 0.5, 아니면 0
  const headGroup = groupOf(deHead);
  const headSlot =
    !headGroup || !headGroup.target.includes(tHead) ? 0 : headGroup.de.filter((i) => isUnit(dm[i])).length <= 1 ? 1 : 0.5;

  // 접사 평행: 독일어 쪽에 접미사(-er)가 있는 짝 중 대응어 쪽에도 접미사(사)가 있는 비율. 독일어에 접미사가 없으면 해당 없음.
  // (대응어에만 접미사가 있는 경우는 한자 접미사(庫·機)처럼 분석기의 분류 탓인 경우가 많아서 따지지 않는다)
  const hasSuffix = (ms: Morpheme[], idx: number[]) => idx.some((i) => ms[i]?.role === "suffix");
  const deSuffixGroups = paired.filter((g) => hasSuffix(dm, g.de));
  const suffix = deSuffixGroups.length === 0 ? null : deSuffixGroups.filter((g) => hasSuffix(tm, g.target)).length / deSuffixGroups.length;

  // ── 의미 ──
  // 독일어 요소 하나의 뜻 점수: 짝의 관계(같음 1, 비슷 0.5) × 근거 강도 배율 ÷ 그 짝에 함께 묶인 독일어 요소 수.
  // (Hand + Schuh 가 glove 하나와 통째로 짝지어졌으면 두 요소가 뜻을 나눠 가진다. 단어 전체의 번역이 같다는 사실만으로 요소의 뜻이 확인된 것은 아니다)
  // 자리로만 짝지은 추정과 짝이 없는 요소는 0.
  const meaningCredit = (i: number) => {
    const g = groupOf(i);
    if (!g || g.target.length === 0 || isGuess(g)) return 0;
    return (RELATION_SCORE[g.relation] * STRENGTH_FACTOR[g.strength ?? "direct"]) / unitCount(dm, g.de);
  };
  const headMeaning = meaningCredit(deHead);
  const modifierMeaning = modifiers.length === 0 ? null : modifiers.reduce((s, i) => s + meaningCredit(i), 0) / modifiers.length;

  const { parts, structure, meaning } = combine({
    kind: kindMatch(de.kind, target.decomposition.kind),
    units,
    headSlot,
    suffix,
    order: orderScore(groups),
    headMeaning,
    modifierMeaning,
  });

  // ── 설명 ──
  const structureNotes: string[] = [];
  if (de.kind !== target.decomposition.kind && kindMatch(de.kind, target.decomposition.kind) < 0.5) {
    structureNotes.push(
      `독일어는 ${KIND_NAME[de.kind]}인데 ${lang} 「${target.decomposition.word}」는 ${KIND_NAME[target.decomposition.kind]}라서 짜임 종류 점수가 낮아요.`,
    );
  }
  for (const g of deSuffixGroups.filter((g) => !hasSuffix(tm, g.target))) {
    structureNotes.push(
      `독일어 「${names(dm, g.de)}」에는 파생 접미사가 있는데 ${lang} 「${names(tm, g.target)}」에는 없어서 접사 평행 점수를 받지 못했어요. (뜻이 같은 건 의미 점수에 따로 반영돼요)`,
    );
  }

  const meaningNotes: string[] = [];
  const guessed = groups.filter(isGuess);
  if (guessed.length > 0) {
    const pairs = guessed.map((g) => `「${names(dm, g.de)}」↔「${names(tm, g.target)}」`).join(", ");
    meaningNotes.push(
      `번역 근거 없이 자리만 보고 짝지은 ${guessed.length}개(${pairs})는 의미 점수에 넣지 않았어요. (구조 점수에는 반영돼요)`,
    );
  }
  for (const g of paired.filter((g) => !isGuess(g) && unitCount(dm, g.de) > 1)) {
    const n = unitCount(dm, g.de);
    meaningNotes.push(
      `「${names(dm, g.de)}」가 「${names(tm, g.target)}」와 통째로 짝지어져서, 요소마다 뜻을 1/${n}씩만 셌어요. (단어 전체의 뜻이 같다고 요소의 뜻까지 확인된 건 아니라서요)`,
    );
  }
  for (const g of paired.filter((g) => !isGuess(g) && g.strength && g.strength !== "direct")) {
    const s = g.strength as Exclude<EvidenceStrength, "direct">;
    meaningNotes.push(
      `「${names(dm, g.de)}」↔「${names(tm, g.target)}」는 ${STRENGTH_NAME[s]} 확인돼서 의미 점수를 ${Math.round(100 * STRENGTH_FACTOR[s])}%만 셌어요.`,
    );
  }

  // 토박이력(참고 지표, 총점에 들어가지 않음): 정렬된 대응어 요소들의 origin 평균
  const alignedT = new Set<number>();
  for (const g of groups) {
    if (g.de.length > 0) g.target.forEach((i) => alignedT.add(i));
  }
  const origin =
    alignedT.size === 0
      ? 0
      : (100 * [...alignedT].reduce((s, i) => s + ORIGIN_SCORE[tm[i].origin], 0)) / alignedT.size;

  const total = (AXIS_POINTS.structure * structure + AXIS_POINTS.meaning * meaning) / 100;

  return {
    lang: target.lang,
    found: true,
    structure: round(structure),
    meaning: round(meaning),
    parts,
    origin: round(origin),
    total: Math.round(total),
    groups,
    structureNotes,
    meaningNotes,
  };
}

export function scoreAnalysis(analysis: Analysis): ScoreBreakdown[] {
  return analysis.targets.map((t) => scoreTarget(analysis.de, t));
}
