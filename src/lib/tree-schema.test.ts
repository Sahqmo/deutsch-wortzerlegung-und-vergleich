import { describe, expect, it } from "vitest";
import { branch, element, list, singleResponse, treeResponse } from "./tree-fixtures";
import { BranchesQuerySchema, BranchesResponseSchema, TreeQuerySchema, TreeResponseSchema, TREE_WORD_MESSAGE } from "./tree-schema";

const message = (r: { success: boolean; error?: { issues: { message: string }[] } }) => r.error?.issues[0].message;

describe("/api/tree 질의", () => {
  it("단어만 주면 나머지는 기본값이다", () => {
    expect(TreeQuerySchema.parse({ word: "Regen" })).toEqual({ word: "Regen", limit: 30, noun: true, minZipf: 0 });
  });

  it("앞뒤 공백을 떼고 유니코드를 합친 꼴(NFC)로 맞춘다", () => {
    expect(TreeQuerySchema.parse({ word: "  Regen " }).word).toBe("Regen");
    expect(TreeQuerySchema.parse({ word: "Äpfel" }).word).toBe("Äpfel"); // A + 결합 분음 부호
  });

  it("글자만으로 된 2~50자 한 단어만 받는다", () => {
    for (const word of ["", " ", "a", "Regen Schirm", "Regen-Schirm", "Regen1", "x".repeat(51), "日本語", "e-Mail"]) {
      const r = TreeQuerySchema.safeParse({ word });
      expect(r.success, word).toBe(false);
      expect(message(r)).toBe(TREE_WORD_MESSAGE);
    }
    for (const word of ["Äpfel", "Fußball", "Öl", "x".repeat(50)]) expect(TreeQuerySchema.safeParse({ word }).success, word).toBe(true);
  });

  it("단어가 없어도 같은 안내 문장이다", () => {
    expect(message(TreeQuerySchema.safeParse({}))).toBe(TREE_WORD_MESSAGE);
  });

  it("주소에서 온 문자열 숫자·플래그를 알맞은 값으로 바꾼다", () => {
    expect(TreeQuerySchema.parse({ word: "Regen", limit: "10", noun: "false", minZipf: "2.5" })).toEqual({ word: "Regen", limit: 10, noun: false, minZipf: 2.5 });
    expect(TreeQuerySchema.parse({ word: "Regen", noun: "1" }).noun).toBe(true);
    expect(TreeQuerySchema.parse({ word: "Regen", noun: "0" }).noun).toBe(false);
  });

  it("범위를 벗어나거나 숫자가 아니면 어느 값이 문제인지 말해 준다", () => {
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", limit: "0" }))).toContain("limit");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", limit: "101" }))).toContain("limit");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", limit: "abc" }))).toContain("limit");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", limit: "" }))).toContain("limit");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", limit: "1.5" }))).toContain("limit");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", minZipf: "9" }))).toContain("minZipf");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", minZipf: "-1" }))).toContain("minZipf");
    expect(message(TreeQuerySchema.safeParse({ word: "Regen", noun: "yes" }))).toContain("noun");
  });
});

describe("/api/tree/branches 질의", () => {
  it("key·side 가 필수이고 나머지는 기본값이다", () => {
    expect(BranchesQuerySchema.parse({ key: "regen", side: "head" })).toEqual({ key: "regen", side: "head", also: [], limit: 30, offset: 0, noun: true, minZipf: 0 });
  });

  it("also 는 같은 요소의 다른 키들(쉼표로 구분, 3개까지)", () => {
    expect(BranchesQuerySchema.parse({ key: "krank", side: "head", also: "kranke" }).also).toEqual(["kranke"]);
    expect(BranchesQuerySchema.parse({ key: "kind", side: "head", also: " kinder , ,kindes " }).also).toEqual(["kinder", "kindes"]);
    expect(BranchesQuerySchema.parse({ key: "kind", side: "head", also: "" }).also).toEqual([]);
    expect(message(BranchesQuerySchema.safeParse({ key: "kind", side: "head", also: "kinder,k nd" }))).toContain("also");
    expect(message(BranchesQuerySchema.safeParse({ key: "kind", side: "head", also: "a1,b2" }))).toContain("also");
    expect(message(BranchesQuerySchema.safeParse({ key: "kind", side: "head", also: "aa,bb,cc,dd" }))).toContain("also");
  });

  it("side 는 head 또는 tail 만", () => {
    expect(message(BranchesQuerySchema.safeParse({ key: "regen", side: "left" }))).toContain("side");
    expect(message(BranchesQuerySchema.safeParse({ key: "regen" }))).toContain("side");
  });

  it("key 는 글자만, offset 은 0 이상의 정수", () => {
    expect(message(BranchesQuerySchema.safeParse({ key: "re gen", side: "tail" }))).toContain("key");
    expect(message(BranchesQuerySchema.safeParse({ side: "tail" }))).toContain("key");
    expect(BranchesQuerySchema.parse({ key: "regenschirm", side: "tail", offset: "30" }).offset).toBe(30);
    expect(message(BranchesQuerySchema.safeParse({ key: "regen", side: "tail", offset: "-1" }))).toContain("offset");
  });
});

describe("서비스 응답", () => {
  it("합성어·단일어 응답을 받아들인다", () => {
    expect(TreeResponseSchema.safeParse(treeResponse()).success).toBe(true);
    expect(TreeResponseSchema.safeParse(singleResponse()).success).toBe(true);
  });

  it("요소 셋 + 경계 둘(연결요소 카드)", () => {
    const r = treeResponse({ word: "Regenschirmständer", links: ["", ""], elements: [element("Regen"), element("Schirm"), element("Ständer")] });
    expect(TreeResponseSchema.safeParse(r).success).toBe(true);
  });

  it("쪼개지 못한 입력은 분석기 요소를 함께 받는다", () => {
    const r = treeResponse({ status: "unverified", links: [], elements: [element("Liebesbriefschreiber", { known: false })], analyzerParts: ["Liebe", "Brief", "Schreibe"] });
    expect(TreeResponseSchema.parse(r).analyzerParts).toEqual(["Liebe", "Brief", "Schreibe"]);
  });

  it("경계 수가 요소 수와 맞지 않으면 거절한다", () => {
    expect(TreeResponseSchema.safeParse(treeResponse({ links: [] })).success).toBe(false);
    expect(TreeResponseSchema.safeParse(treeResponse({ links: ["", "s"] })).success).toBe(false);
  });

  it("compound 가 아닌데 요소가 여럿이면 거절한다", () => {
    expect(TreeResponseSchema.safeParse(treeResponse({ status: "single" })).success).toBe(false);
    expect(TreeResponseSchema.safeParse(treeResponse({ status: "unverified" })).success).toBe(false);
  });

  it("요소가 없거나 모르는 값이 섞이면 거절한다", () => {
    expect(TreeResponseSchema.safeParse(treeResponse({ elements: [], links: [] })).success).toBe(false);
    expect(TreeResponseSchema.safeParse(treeResponse({ elements: [element("Regen", { head: list([branch({ via: "root" as never })]) }), element("Schirm")] })).success).toBe(false);
    expect(TreeResponseSchema.safeParse(treeResponse({ elements: [element("Regen", { head: list([branch({ source: "news" as never })]) }), element("Schirm")] })).success).toBe(false);
    expect(TreeResponseSchema.safeParse({ ...treeResponse(), wordKey: undefined }).success).toBe(false);
  });

  it("가지 목록: 음수 개수·빠진 more 를 거절한다", () => {
    expect(BranchesResponseSchema.safeParse({ key: "regen", side: "head", ...list() }).success).toBe(true);
    expect(BranchesResponseSchema.safeParse({ key: "regen", side: "head", ...list([], { total: -1 }) }).success).toBe(false);
    expect(BranchesResponseSchema.safeParse({ key: "regen", side: "head", ...list([{ ...branch(), more: undefined } as never]) }).success).toBe(false);
    expect(BranchesResponseSchema.safeParse({ key: "regen", side: "up", ...list() }).success).toBe(false);
  });
});
