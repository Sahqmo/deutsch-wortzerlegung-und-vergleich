import { describe, expect, it } from "vitest";
import { branch } from "./tree-fixtures";
import {
  FAINT_BELOW,
  PAGE_SIZE,
  branchText,
  branchTitle,
  capitalizeFirst,
  cardFontRem,
  formatMore,
  isFaint,
  linkChip,
  mergeBranches,
  remaining,
  sideCaption,
} from "./tree-view";

describe("카드 크기", () => {
  it("빈도가 높을수록 커지고 범위를 벗어나지 않는다", () => {
    const sizes = [0, 1, 2, 3, 4, 5, 5.5].map(cardFontRem);
    expect(sizes).toEqual([...sizes].sort((a, b) => a - b));
    expect(new Set(sizes).size).toBe(sizes.length);
    expect(cardFontRem(0)).toBe(0.82);
    expect(cardFontRem(5.5)).toBe(1.5);
  });

  it("범위 밖이거나 이상한 값도 안전하다", () => {
    expect(cardFontRem(-3)).toBe(0.82);
    expect(cardFontRem(99)).toBe(1.5);
    expect(cardFontRem(NaN)).toBe(0.82);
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
