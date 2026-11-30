import { describe, expect, it } from "vitest";
import { branch } from "./tree-fixtures";
import {
  FAINT_BELOW,
  LEVEL_RATIO,
  PAGE_SIZE,
  SIZE_SPAN,
  branchText,
  branchTitle,
  capitalizeFirst,
  cardFontSize,
  cardScale,
  formatMore,
  isFaint,
  levelFactor,
  linkChip,
  mergeBranches,
  relativeFrequency,
  remaining,
  sideCaption,
} from "./tree-view";

describe("카드 크기", () => {
  it("열에서 가장 흔한 말은 그 단계의 최대 크기다 (상대값 1). 1단계는 가운데 카드의 0.85배이고 CSS 변수로 가운데 카드와 같은 값을 참조한다", () => {
    expect(cardScale(4.85, 4.85)).toBe(1);
    expect(cardScale(3.69, 3.69)).toBe(1);
    expect(cardFontSize(3.69, 3.69)).toBe("calc(0.8rem + (max(var(--tree-center-size) * 0.85, 0.8rem) - 0.8rem) * 1)");
    expect(cardFontSize(3.69, 3.69, 1)).toBe(cardFontSize(3.69, 3.69));
  });

  it("같은 열에서는 빈도가 높을수록 커진다", () => {
    const top = 3.7; // Regen 의 오른쪽 열처럼 최고 빈도 3.7
    const zipfs = [3.7, 3.4, 3.0, 2.8, 2.4, 2.25]; // 모두 SIZE_SPAN 안(3.7 − 1.5 = 2.2 보다 높음)
    const scales = zipfs.map((z) => cardScale(z, top));
    expect(scales).toEqual([...scales].sort((a, b) => b - a));
    expect(new Set(scales).size).toBe(scales.length); // 빈도가 다르면 크기도 다르다 (큰 덩어리로 뭉치지 않는다)
  });

  it("열의 최고 빈도보다 SIZE_SPAN 이상 드문 말은 모두 가장 작다 (상대값 0)", () => {
    expect(cardScale(3.7 - SIZE_SPAN, 3.7)).toBe(0);
    expect(cardScale(1, 3.7)).toBe(0);
    expect(cardFontSize(1, 3.7)).toBe("calc(0.8rem + (max(var(--tree-center-size) * 0.85, 0.8rem) - 0.8rem) * 0)");
  });

  it("한 열의 위쪽 10개 사이의 차이가 크다 (맨 위 카드의 절반 가까이까지 작아진다)", () => {
    // Regen 의 오른쪽 열의 위쪽 10개 (실제 값)
    const zipfs = [3.69, 3.62, 3.39, 3.36, 3.27, 3.13, 3.0, 2.98, 2.95, 2.92];
    const scales = zipfs.map((z) => cardScale(z, zipfs[0]));
    expect(scales[0] - scales[scales.length - 1]).toBeGreaterThan(0.45);
  });

  it("코퍼스에 없는 말(빈도 0)은 가장 작다", () => {
    expect(cardScale(0, 3.7)).toBe(0);
    expect(cardScale(0, 0)).toBe(0);
  });

  it("아주 드문 말뿐인 열은 맨 위 카드도 가운데 카드보다 작다", () => {
    expect(cardScale(2, 2)).toBe(1); // 기준(2) 이상이면 가운데 카드와 같다
    expect(cardScale(1, 1)).toBeLessThan(1);
    expect(cardScale(0.5, 0.5)).toBeLessThan(cardScale(1, 1));
    expect(cardScale(0.5, 0.5)).toBeGreaterThan(0);
  });

  it("처음 보인 카드는 \"더 보기\" 로 열이 늘어나도 크기가 바뀌지 않는다 (기준이 첫 카드의 빈도라서)", () => {
    const first = [4.4, 4.0, 3.9];
    const later = [3.1, 2.2, 0];
    const before = first.map((z) => cardScale(z, first[0]));
    const after = first.map((z) => cardScale(z, [...first, ...later][0]));
    expect(after).toEqual(before);
  });

  it("범위 밖이거나 이상한 값도 안전하다", () => {
    expect(cardScale(-3, 2)).toBe(0);
    expect(cardScale(NaN, 2)).toBe(0);
    expect(cardScale(2.5, NaN)).toBe(cardScale(2.5, 2.5)); // 기준을 모르면 자기 자신이 기준
    expect(cardScale(5, 2)).toBe(cardScale(5, 5)); // 기준보다 높은 값이 오면 그 값이 기준
    expect(cardScale(99, 99)).toBe(1);
  });
});

describe("깊이에 따른 크기", () => {
  it("한 단계 깊어질 때마다 그 단계의 최대 크기가 같은 비율로 줄어든다", () => {
    expect(levelFactor(1)).toBe(LEVEL_RATIO);
    expect(levelFactor(2)).toBeCloseTo(LEVEL_RATIO ** 2, 3);
    expect(levelFactor(3)).toBeCloseTo(LEVEL_RATIO ** 3, 3);
    const f = [1, 2, 3, 4, 5].map(levelFactor);
    expect(f).toEqual([...f].sort((a, b) => b - a));
    expect(f[0]).toBeLessThan(1); // 처음 뻗은 가지도 가운데 카드보다는 작다
  });

  it("같은 빈도라도 깊은 열의 카드가 더 작다", () => {
    const size = (level: number) => cardFontSize(3.5, 3.5, level);
    expect(size(1)).not.toBe(size(2));
    expect(size(2)).toContain("* 0.7225,"); // 0.85²
    expect(size(3)).toContain("* 0.6141,"); // 0.85³
  });

  it("level 이 이상한 값이면 1단계로 본다", () => {
    expect(levelFactor(0)).toBe(LEVEL_RATIO);
    expect(levelFactor(NaN)).toBe(LEVEL_RATIO);
    expect(levelFactor(-2)).toBe(LEVEL_RATIO);
  });
});

describe("열 안의 상대 빈도 (캔버스에서 부모와의 거리에 쓴다)", () => {
  it("열에서 가장 흔한 말이 1이고, 드물수록 작아지며, SIZE_SPAN 이상 드물거나 코퍼스에 없으면 0이다", () => {
    expect(relativeFrequency(3.7, 3.7)).toBe(1);
    expect(relativeFrequency(3.7 - SIZE_SPAN / 2, 3.7)).toBeCloseTo(0.5, 2);
    expect(relativeFrequency(3.7 - SIZE_SPAN, 3.7)).toBe(0);
    expect(relativeFrequency(0, 3.7)).toBe(0);
    expect(relativeFrequency(NaN, 3.7)).toBe(0);
  });

  it("카드 크기와 달리 드문 말뿐인 열에서도 맨 위 카드는 1이다 (그 열에서 가장 가까이 놓이게)", () => {
    expect(relativeFrequency(0.5, 0.5)).toBe(1);
    expect(cardScale(0.5, 0.5)).toBeLessThan(1);
  });

  it("카드 크기(cardScale)는 이 값에 열의 보정을 곱한 것이다", () => {
    for (const [z, top] of [[3.5, 3.7], [2.4, 4.0], [1.2, 1.6]] as const) {
      expect(cardScale(z, top)).toBeLessThanOrEqual(relativeFrequency(z, top));
    }
    expect(cardScale(3.5, 4)).toBe(relativeFrequency(3.5, 4)); // 최고 빈도가 2 이상이면 보정 없음
  });
});

describe("흐림", () => {
  it("기준보다 드문 말만 흐리다", () => {
    expect(isFaint(FAINT_BELOW - 0.01)).toBe(true);
    expect(isFaint(FAINT_BELOW)).toBe(false);
    expect(isFaint(0)).toBe(true);
    expect(isFaint(3.4)).toBe(false);
  });
});

describe("글자", () => {
  it("오른쪽 가지는 앞에, 왼쪽 가지는 뒤에 하이픈", () => {
    expect(branchText("head", "Schirm")).toBe("-Schirm");
    expect(branchText("tail", "Stark")).toBe("Stark-");
  });

  it("연결요소는 -s- 모양, 없으면 null", () => {
    expect(linkChip("s")).toBe("-s-");
    expect(linkChip("en")).toBe("-en-");
    expect(linkChip("")).toBeNull();
  });

  it("첫 글자만 대문자로 (소문자 요소 arbeit → Arbeit, ä 도 처리)", () => {
    expect(capitalizeFirst("arbeit")).toBe("Arbeit");
    expect(capitalizeFirst("Versicherung")).toBe("Versicherung");
    expect(capitalizeFirst("ärger")).toBe("Ärger");
    expect(capitalizeFirst("")).toBe("");
  });

  it("쪽 제목", () => {
    expect(sideCaption("head", "Regen")).toBe("Regen + …");
    expect(sideCaption("tail", "Regen")).toBe("… + Regen");
  });

  it("배지 숫자는 99 를 넘으면 99+", () => {
    expect(formatMore(7)).toBe("7");
    expect(formatMore(99)).toBe("99");
    expect(formatMore(100)).toBe("99+");
  });
});

describe("더 보기", () => {
  it("아직 안 보인 개수는 음수가 되지 않는다", () => {
    expect(remaining(66, PAGE_SIZE)).toBe(56);
    expect(remaining(5, PAGE_SIZE)).toBe(0);
    expect(remaining(0, 0)).toBe(0);
  });

  it("다음 쪽을 이어 붙이되 겹치는 key 는 한 번만", () => {
    const a = branch({ key: "regenbogen" });
    const b = branch({ key: "regenwald" });
    const c = branch({ key: "regenschirm" });
    expect(mergeBranches([a, b], [b, c]).map((x) => x.key)).toEqual(["regenbogen", "regenwald", "regenschirm"]);
    expect(mergeBranches([], [a, a]).map((x) => x.key)).toEqual(["regenbogen"]);
    expect(mergeBranches([a], [])).toEqual([a]);
  });
});

describe("카드 설명", () => {
  it("보통 가지는 합성어와 빈도만", () => {
    const text = branchTitle(branch({ display: "Regenbogen", zipf: 3.7 }));
    expect(text).toBe("Regenbogen · 빈도 지수 3.7");
  });

  it("말뭉치에서만 나온 가지·말 모양만 같은 가지는 이유를 덧붙인다", () => {
    const text = branchTitle(branch({ source: "corpus", via: "surface", zipf: 1.6 }));
    expect(text).toContain("덜 확실해요");
    expect(text).toContain("말 모양만 같아서");
  });
});
