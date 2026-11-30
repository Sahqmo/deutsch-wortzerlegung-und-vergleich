import { describe, expect, it } from "vitest";
import { DEMO_ANALYSES, findDemo } from "./demo";
import { isGuess, normalizeAlignment, scoreAnalysis, scoreTarget } from "./score";
import { AnalysisSchema, type TargetResult } from "./schema";

const kugel = findDemo("Kugelschreiber")!;
const byLang = (a = kugel) => Object.fromEntries(scoreAnalysis(a).map((s) => [s.lang, s]));

describe("scoring (검산 예시)", () => {
  it("Kugelschreiber ↔ 볼펜 = 80% (구조 90: 접사 평행만 0 / 의미 70: 핵심어 schreib~펜 비슷 0.5, 수식어 Kugel=볼 1. 토박이력 30은 총점에 안 들어간다)", () => {
    const ko = byLang().ko;
    expect(ko.structure).toBe(90);
    expect(ko.meaning).toBe(70);
    expect(ko.origin).toBe(30);
    expect(ko.total).toBe(80);
  });

  it("Kugelschreiber ↔ ballpoint pen = 73% (point 가 더 붙어서 요소 대응 2/3)", () => {
    const en = byLang().en;
    expect(en.structure).toBeCloseTo(76.7, 1);
    expect(en.meaning).toBe(70);
    expect(en.origin).toBe(100);
    expect(en.total).toBe(73);
  });

  it("볼펜이 ballpoint pen 보다 높다", () => {
    const s = byLang();
    expect(s.ko.total).toBeGreaterThan(s.en.total);
  });

  it("Handschuh ↔ glove 처럼 단일어 하나와 통째로 짝지어지면 낮다 (예전 공식은 58%)", () => {
    const en = byLang(findDemo("Handschuh")!).en;
    expect(en.structure).toBe(25); // 짜임 종류 0, 요소 대응 0.25, 핵심어 자리 0.5 (순서·접사는 해당 없음)
    expect(en.meaning).toBe(25); // 비슷 0.5 를 두 요소가 나눠 가짐
    expect(en.total).toBe(25);
    expect(en.structureNotes.some((n) => n.includes("단일어"))).toBe(true);
    expect(en.meaningNotes.some((n) => n.includes("통째로"))).toBe(true);
  });

  it("Krankenhaus: 병원(병+원)이 hospital 보다 훨씬 높다", () => {
    const s = byLang(findDemo("Krankenhaus")!);
    expect(s.ko.structure).toBe(100);
    expect(s.ko.meaning).toBe(70);
    expect(s.ko.total).toBe(85);
    expect(s.en.total).toBe(25);
  });
});

describe("하위 항목 (parts)", () => {
  it("구조 5개 + 의미 2개 항목이 있고, 배점 합은 축마다 50", () => {
    for (const a of DEMO_ANALYSES) {
      for (const s of scoreAnalysis(a)) {
        if (!s.found) continue;
        expect(s.parts.map((p) => p.key)).toEqual(["kind", "units", "headSlot", "suffix", "order", "headMeaning", "modifierMeaning"]);
        for (const axis of ["structure", "meaning"] as const) {
          const sum = s.parts.filter((p) => p.axis === axis).reduce((n, p) => n + p.max, 0);
          expect(sum, `${a.input} ${s.lang} ${axis}`).toBeCloseTo(50, 0);
        }
      }
    }
  });

  it("짝이 하나뿐이면 순서는 해당 없음(null)이고, 배점은 다른 구조 항목에 나눠 준다", () => {
    const en = byLang(findDemo("Handschuh")!).en;
    const order = en.parts.find((p) => p.key === "order")!;
    expect(order.value).toBeNull();
    expect(order.max).toBe(0);
    expect(en.parts.find((p) => p.key === "units")!.max).toBe(25); // 20 × 50/40
  });

  it("구조·의미 점수는 하위 항목의 배점 가중 평균이다", () => {
    const ko = byLang().ko;
    for (const axis of ["structure", "meaning"] as const) {
      const ps = ko.parts.filter((p) => p.axis === axis && p.value !== null);
      const avg = ps.reduce((n, p) => n + (p.value! * p.max) / 50, 0);
      expect(ko[axis]).toBeCloseTo(avg, 0);
    }
  });

  it("대응어가 없으면 parts 는 비어 있다", () => {
    const ko = structuredClone(kugel.targets[1]);
    ko.found = false;
    expect(scoreTarget(kugel.de, ko).parts).toEqual([]);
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
    // 접사 평행 항목(배점 5, 순서가 해당 없어 구조 45점 중 5) 만큼의 차이
    expect(sKo.structure - sEn.structure).toBeCloseTo((100 * 5) / 45, 1);
    expect(sEn.parts.find((p) => p.key === "suffix")!.value).toBe(0);
    expect(sKo.parts.find((p) => p.key === "suffix")!.value).toBe(100);
  });

  it("독일어에 접미사가 없으면 접사 평행은 해당 없음이다", () => {
    const noSuffixDe = { ...de, morphemes: de.morphemes.slice(0, 2) };
    const a = scoreTarget(noSuffixDe, { ...en, alignment: [{ de: [0], target: [], relation: "missing" as const, note: "" }, { de: [1], target: [0], relation: "same" as const, note: "" }] });
    const suffix = a.parts.find((p) => p.key === "suffix")!;
    expect(suffix.value).toBeNull();
    expect(suffix.max).toBe(0);
    // 짜임 종류 0.5(합성↔파생), 요소 대응 0.5(krank 짝 없음), 핵심어 자리 1 → (5 + 10 + 10) / 40
    expect(a.structure).toBeCloseTo(62.5, 1);
  });

  it("모든 구조 항목이 맞으면 구조 점수는 100", () => {
    const perfect = scoreTarget(
      { ...de, kind: "derived" as const, morphemes: de.morphemes.slice(1) },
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
    expect(s.meaning).toBe(100); // 수식어가 없어서 핵심어 뜻만으로 센다
    // 짜임 종류 0.3(파생↔단일), 요소 대응 1, 핵심어 자리 1, 접사 평행 0 → (3 + 20 + 10 + 0) / 45
    expect(s.structure).toBeCloseTo(73.3, 1);
    expect(s.total).toBe(87);
  });

  it("깎인 이유가 붙는다 (짜임 종류가 다름, 접미사가 짝이 없음)", () => {
    const s = scoreTarget(de, health);
    expect(s.structureNotes).toHaveLength(2);
    expect(s.structureNotes[0]).toContain("파생어");
    expect(s.structureNotes[0]).toContain("단일어");
    expect(s.structureNotes[1]).toContain("Gesund + -heit");
    expect(s.structureNotes[1]).toContain("health");
    expect(s.structureNotes[1]).toContain("접사 평행");
  });

  it("깎인 것이 없으면 설명도 없다", () => {
    const withSuffix = structuredClone(health);
    withSuffix.decomposition.kind = "derived";
    withSuffix.decomposition.morphemes = [
      { surface: "heal", lemma: "heal", gloss: "", role: "root", origin: "native" },
      { surface: "-th", lemma: "-th", gloss: "", role: "suffix", origin: "native" },
    ];
    withSuffix.alignment = [{ de: [0, 1], target: [0, 1], relation: "same", note: "" }];
    expect(scoreTarget(de, withSuffix).structureNotes).toEqual([]);
  });

  it("대응어에도 접미사가 짝지어지면 깎지 않는다", () => {
    const withSuffix = structuredClone(health);
    withSuffix.decomposition.kind = "derived";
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
    t.decomposition.kind = "derived";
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
    expect(evidence.meaning).toBe(70); // 핵심어 Schuh 0.5 × 30 + 수식어 Hand 1 × 20
    expect(guessed.meaning).toBe(40); // 핵심어 0 × 30 + 수식어 1 × 20
    expect(guessed.structure).toBe(evidence.structure); // 구조 점수는 자리 기준 짝도 그대로 반영
    expect(guessed.total).toBeLessThan(evidence.total);
  });

  it("basis 가 없으면 근거 있는 짝으로 본다 (이전 데이터와 호환)", () => {
    expect(scoreTarget(de, mk("native")).meaning).toBe(70);
  });

  it("핵심어가 어긋나면 수식어가 어긋날 때보다 더 깎인다", () => {
    const headOff = mk("native");
    headOff.alignment = [
      { de: [0], target: [0], relation: "same", note: "" },
      { de: [1], target: [1], relation: "related", note: "" },
    ];
    const modOff = mk("native");
    modOff.alignment = [
      { de: [0], target: [0], relation: "related", note: "" },
      { de: [1], target: [1], relation: "same", note: "" },
    ];
    expect(scoreTarget(de, headOff).meaning).toBe(70);
    expect(scoreTarget(de, modOff).meaning).toBe(80);
  });

  it("영어를 거쳐서만 확인된 짝은 의미 점수를 85%만 세고 이유를 붙인다", () => {
    const pivot = mk("native");
    pivot.alignment = [
      { de: [0], target: [0], relation: "same", note: "", strength: "pivot" },
      { de: [1], target: [1], relation: "related", note: "" },
    ];
    const s = scoreTarget(de, pivot);
    expect(s.meaning).toBe(64); // 핵심어 0.5 × 30 + 수식어 0.85 × 20
    expect(s.meaningNotes.some((n) => n.includes("영어 번역을 거쳐서만") && n.includes("Hand"))).toBe(true);
    expect(normalizeAlignment(de, pivot)[0].strength).toBe("pivot");
  });

  it("strength 가 없으면 직접 번역으로 본다 (이전 데이터와 호환)", () => {
    const direct = mk("native");
    direct.alignment = direct.alignment.map((g) => ({ ...g, strength: "direct" as const }));
    expect(scoreTarget(de, direct).meaning).toBe(scoreTarget(de, mk("native")).meaning);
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
