import { describe, expect, it } from "vitest";
import { DEMO_ANALYSES, findDemo } from "./demo";
import { isGuess, normalizeAlignment, scoreAnalysis, scoreTarget } from "./score";
import { AnalysisSchema, type TargetResult } from "./schema";

const kugel = findDemo("Kugelschreiber")!;
const byLang = (a = kugel) => Object.fromEntries(scoreAnalysis(a).map((s) => [s.lang, s]));

describe("scoring (설계.md 검산 예시)", () => {
  it("Kugelschreiber ↔ 볼펜 = 85% (구조 95, 의미 75의 평균. 외래어라 토박이력 30은 참고만 하고 총점에는 안 들어간다)", () => {
    const ko = byLang().ko;
    expect(ko.structure).toBe(95);
    expect(ko.meaning).toBe(75);
    expect(ko.origin).toBe(30);
    expect(ko.total).toBe(85);
  });

  it("Kugelschreiber ↔ ballpoint pen = 61% (point 가 추가됨, 접미사 없음 -5)", () => {
    const en = byLang().en;
    expect(en.structure).toBeCloseTo(71.7, 1);
    expect(en.meaning).toBe(50);
    expect(en.origin).toBe(100);
    expect(en.total).toBe(61);
  });

  it("볼펜이 ballpoint pen 보다 높다", () => {
    const s = byLang();
    expect(s.ko.total).toBeGreaterThan(s.en.total);
  });
});

describe("robustness", () => {
  it("모든 데모 데이터가 스키마를 통과하고 점수가 0~100 범위", () => {
    for (const a of DEMO_ANALYSES) {
      expect(AnalysisSchema.safeParse(a).success).toBe(true);
      for (const s of scoreAnalysis(a)) {
        expect(s.total).toBeGreaterThanOrEqual(0);
        expect(s.total).toBeLessThanOrEqual(100);
      }
    }
  });

  it("정렬에서 빠진 요소는 missing/added 로 채워진다", () => {
    const ko = structuredClone(kugel.targets[1]);
    ko.alignment = [{ de: [0], target: [0], relation: "same", note: "" }];
    const groups = normalizeAlignment(kugel.de, ko);
    expect(groups.filter((g) => g.relation === "missing")).toHaveLength(2);
    expect(groups.filter((g) => g.relation === "added")).toHaveLength(1);
  });

  it("범위를 벗어난 인덱스와 중복 배정은 무시된다", () => {
    const ko = structuredClone(kugel.targets[1]);
    ko.alignment = [
      { de: [0, 99], target: [0], relation: "same", note: "" },
      { de: [0], target: [1], relation: "same", note: "중복" },
      { de: [1, 2], target: [1], relation: "related", note: "" },
    ];
    const groups = normalizeAlignment(kugel.de, ko);
    expect(groups[0].de).toEqual([0]);
    // 두 번째 그룹은 de 가 이미 쓰였으므로 target 만 남아 added 로 바뀌었다가, target 1 은 세 번째 그룹과 충돌
    expect(groups.every((g) => g.de.every((i) => i < 3))).toBe(true);
  });

  it("대응어가 없으면 0점", () => {
    const ko = structuredClone(kugel.targets[1]);
    ko.found = false;
    expect(scoreTarget(kugel.de, ko).total).toBe(0);
  });

  it("순서가 뒤집히면 구조 점수가 깎인다", () => {
    const ko = structuredClone(kugel.targets[1]);
    ko.alignment = [
      { de: [0], target: [1], relation: "same", note: "" },
      { de: [1, 2], target: [0], relation: "related", note: "" },
    ];
    expect(scoreTarget(kugel.de, ko).structure).toBeLessThan(100);
  });
});

describe("파생 접미사 평행성 · 한자어 토박이력", () => {
  // Krankenpfleger ↔ 간호사 / nurse (krank 는 대응 없음, Pfleg+er 는 대응어 전체와 짝)
  const de = {
    word: "Krankenpfleger",
    kind: "compound" as const,
    morphemes: [
      { surface: "krank", lemma: "krank", gloss: "아픈", role: "root" as const, origin: "native" as const },
      { surface: "Pfleg", lemma: "pflegen", gloss: "돌보다", role: "root" as const, origin: "native" as const },
      { surface: "-er", lemma: "-er", gloss: "~하는 사람", role: "suffix" as const, origin: "native" as const },
    ],
    linking: ["en"],
  };
  const mk = (lang: "en" | "ko", morphemes: { surface: string; role: "root" | "suffix"; origin: "native" | "sino" }[]) => ({
    lang,
    found: true,
    confidence: "high" as const,
    comment: "",
    decomposition: {
      word: morphemes.map((m) => m.surface).join(""),
      kind: "derived" as const,
      linking: [],
      morphemes: morphemes.map((m) => ({ ...m, lemma: m.surface, gloss: "" })),
    },
    alignment: [
      { de: [0], target: [], relation: "missing" as const, note: "" },
      { de: [1, 2], target: morphemes.map((_, i) => i), relation: "same" as const, note: "" },
    ],
  });
  const en = mk("en", [{ surface: "nurse", role: "root", origin: "native" }]);
  const ko = mk("ko", [
    { surface: "간호", role: "root", origin: "sino" },
    { surface: "사", role: "suffix", origin: "sino" },
  ]);

  it("-er 에 대응어도 접미사(사)가 짝지어지면 구조 점수가 더 높다", () => {
    const sEn = scoreTarget(de, en);
    const sKo = scoreTarget(de, ko);
    expect(sKo.structure).toBeGreaterThan(sEn.structure);
    // 가산점 +10(평행) 과 감점 -10(대응어에 접미사 없음)의 차이
    expect(sKo.structure - sEn.structure).toBeCloseTo(20, 1);
  });

  it("대응어에 접미사가 없다고 감점하지는 않는다", () => {
    const noSuffixDe = { ...de, morphemes: de.morphemes.slice(0, 2) };
    const a = scoreTarget(noSuffixDe, { ...en, alignment: [{ de: [0], target: [], relation: "missing" as const, note: "" }, { de: [1], target: [0], relation: "same" as const, note: "" }] });
    expect(a.structure).toBeCloseTo(65, 0);
  });

  it("가산 후에도 구조 점수는 100을 넘지 않는다", () => {
    const perfect = scoreTarget(
      { ...de, morphemes: de.morphemes.slice(1) },
      { ...ko, alignment: [{ de: [0, 1], target: [0, 1], relation: "same" as const, note: "" }] },
    );
    expect(perfect.structure).toBe(100);
  });

  it("한자어(sino)는 토박이력 0.9, 외래어는 0.3", () => {
    expect(scoreTarget(de, ko).origin).toBe(90);
  });

  it("한국어 간호사가 영어 nurse 보다 높게 나온다", () => {
    expect(scoreTarget(de, ko).total).toBeGreaterThan(scoreTarget(de, en).total);
  });
});

describe("독일어에만 있는 파생 접미사 (뜻이 같아도 짜임은 조금 다르다)", () => {
  // Gesund + -heit ↔ health : 뜻은 같지만 독일어는 2개 요소, 영어는 1개
  const de = {
    word: "Gesundheit",
    kind: "derived" as const,
    linking: [],
    morphemes: [
      { surface: "Gesund", lemma: "gesund", gloss: "healthy", role: "root" as const, origin: "native" as const },
      { surface: "-heit", lemma: "-heit", gloss: "성질(명사화)", role: "suffix" as const, origin: "native" as const },
    ],
  };
  const health: TargetResult = {
    lang: "en",
    found: true,
    confidence: "high",
    comment: "",
    decomposition: {
      word: "health",
      kind: "simplex",
      linking: [],
      morphemes: [{ surface: "health", lemma: "health", gloss: "", role: "root", origin: "native" }],
    },
    alignment: [{ de: [0, 1], target: [0], relation: "same", note: "" }],
  };

  it("뜻은 그대로 100, 구조만 깎인다", () => {
    const s = scoreTarget(de, health);
    expect(s.meaning).toBe(100);
    expect(s.structure).toBe(90);
    expect(s.total).toBe(95);
  });

  it("감점에는 이유가 붙는다 (파츠 수가 달라서 조금 깎음)", () => {
    const s = scoreTarget(de, health);
    expect(s.structureNotes).toHaveLength(1);
    expect(s.structureNotes[0]).toContain("Gesund + -heit");
    expect(s.structureNotes[0]).toContain("health");
    expect(s.structureNotes[0]).toContain("2파츠");
    expect(s.structureNotes[0]).toContain("1파츠");
    expect(s.structureNotes[0]).toContain("10점");
  });

  it("감점이 없으면 설명도 없다", () => {
    const withSuffix = structuredClone(health);
    withSuffix.decomposition.morphemes = [
      { surface: "heal", lemma: "heal", gloss: "", role: "root", origin: "native" },
      { surface: "-th", lemma: "-th", gloss: "", role: "suffix", origin: "native" },
    ];
    withSuffix.alignment = [{ de: [0, 1], target: [0, 1], relation: "same", note: "" }];
    expect(scoreTarget(de, withSuffix).structureNotes).toEqual([]);
  });

  it("대응어에도 접미사가 짝지어지면 깎지 않는다", () => {
    const withSuffix = structuredClone(health);
    withSuffix.decomposition.morphemes = [
      { surface: "heal", lemma: "heal", gloss: "", role: "root", origin: "native" },
      { surface: "-th", lemma: "-th", gloss: "", role: "suffix", origin: "native" },
    ];
    withSuffix.alignment = [{ de: [0, 1], target: [0, 1], relation: "same", note: "" }];
    expect(scoreTarget(de, withSuffix).structure).toBe(100);
  });

  it("대응어에만 접미사가 있는 경우(한자 접미사 등)는 깎지 않는다", () => {
    const de2 = { ...de, morphemes: [de.morphemes[0]] };
    const t = structuredClone(health);
    t.decomposition.morphemes = [
      { surface: "冷蔵", lemma: "冷蔵", gloss: "", role: "root", origin: "sino" },
      { surface: "庫", lemma: "庫", gloss: "", role: "suffix", origin: "sino" },
    ];
    t.alignment = [{ de: [0], target: [0, 1], relation: "same", note: "" }];
    expect(scoreTarget(de2, t).structure).toBe(100);
  });
});

describe("총점 구성 · 번역 근거 없는 추정 (탐색 지표 표시 정책)", () => {
  const de = {
    word: "Handschuh",
    kind: "compound" as const,
    linking: [],
    morphemes: [
      { surface: "Hand", lemma: "Hand", gloss: "hand", role: "root" as const, origin: "native" as const },
      { surface: "Schuh", lemma: "Schuh", gloss: "shoe", role: "root" as const, origin: "native" as const },
    ],
  };
  const mk = (origin: "native" | "loan", basis?: "evidence" | "position"): TargetResult => ({
    lang: "ko",
    found: true,
    confidence: "high",
    comment: "",
    decomposition: {
      word: "xy",
      kind: "compound",
      linking: [],
      morphemes: [
        { surface: "x", lemma: "x", gloss: "", role: "root", origin },
        { surface: "y", lemma: "y", gloss: "", role: "root", origin },
      ],
    },
    alignment: [
      { de: [0], target: [0], relation: "same", note: "" },
      { de: [1], target: [1], relation: "related", note: "", ...(basis ? { basis } : {}) },
    ],
  });

  it("토박이력은 계산하지만 총점에는 들어가지 않는다", () => {
    const native = scoreTarget(de, mk("native"));
    const loan = scoreTarget(de, mk("loan"));
    expect(native.origin).toBe(100);
    expect(loan.origin).toBe(30);
    expect(loan.total).toBe(native.total);
  });

  it("총점은 구조와 의미의 평균이다", () => {
    const s = scoreTarget(de, mk("native"));
    expect(s.total).toBe(Math.round((s.structure + s.meaning) / 2));
  });

  it("번역 근거 없이 자리로만 짝지은 그룹은 의미 점수 0으로 센다 (근거 있는 related 는 0.5)", () => {
    const evidence = scoreTarget(de, mk("native", "evidence"));
    const guessed = scoreTarget(de, mk("native", "position"));
    expect(evidence.meaning).toBe(75); // (1 + 0.5) / 2
    expect(guessed.meaning).toBe(50); // (1 + 0) / 2
    expect(guessed.structure).toBe(evidence.structure); // 구조 점수는 자리 기준 짝도 그대로 반영
    expect(guessed.total).toBeLessThan(evidence.total);
  });

  it("basis 가 없으면 근거 있는 짝으로 본다 (이전 데이터와 호환)", () => {
    expect(scoreTarget(de, mk("native")).meaning).toBe(75);
  });

  it("의미 점수에서 뺐으면 이유가 붙고, 아니면 붙지 않는다", () => {
    const guessed = scoreTarget(de, mk("native", "position"));
    expect(guessed.meaningNotes).toHaveLength(1);
    expect(guessed.meaningNotes[0]).toContain("Schuh");
    expect(guessed.meaningNotes[0]).toContain("의미 점수에 넣지 않았어요");
    expect(scoreTarget(de, mk("native")).meaningNotes).toEqual([]);
    expect(scoreTarget(de, { ...mk("native"), found: false }).meaningNotes).toEqual([]);
  });

  it("짝이 없는 그룹(added/missing)에 붙은 basis 는 무시한다", () => {
    const t = mk("native", "position");
    t.alignment = [
      { de: [0], target: [0], relation: "same", note: "" },
      { de: [1], target: [], relation: "missing", note: "", basis: "position" },
    ];
    const groups = normalizeAlignment(de, t);
    expect(groups.every((g) => g.basis === undefined)).toBe(true);
    expect(scoreTarget(de, t).meaningNotes).toEqual([]);
  });

  it("정렬 정리를 거쳐도 basis 가 유지된다", () => {
    const groups = normalizeAlignment(de, mk("native", "position"));
    expect(groups.filter((g) => isGuess(g))).toHaveLength(1);
  });
});
