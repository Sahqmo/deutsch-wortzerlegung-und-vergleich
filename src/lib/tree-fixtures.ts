import type { Branch, BranchList, TreeElement, TreeResponse } from "./tree-schema";

/** 테스트용 응답 조각. 서비스(tree_server.py)가 실제로 돌려주는 모양이다. */

export const branch = (o: Partial<Branch> = {}): Branch => ({
  key: "regenschirm",
  display: "Regenschirm",
  part: "Schirm",
  link: "",
  via: "lemma",
  source: "wiktionary",
  zipf: 3.39,
  more: { head: 2, tail: 0 },
  ...o,
});

export const list = (items: Branch[] = [branch()], o: Partial<BranchList> = {}): BranchList => ({ total: items.length, offset: 0, items, ...o });

export const element = (text = "Regen", o: Partial<TreeElement> = {}): TreeElement => ({
  text,
  key: text.toLowerCase(),
  keys: [text.toLowerCase()],
  zipf: 4.63,
  known: true,
  head: list(),
  tail: list([branch({ key: "dauerregen", display: "Dauerregen", part: "Dauer", zipf: 3.05, more: { head: 1, tail: 0 } })]),
  ...o,
});

export const treeResponse = (o: Partial<TreeResponse> = {}): TreeResponse => ({
  input: "regenschirm",
  word: "Regenschirm",
  wordKey: "regenschirm",
  status: "compound",
  links: [""],
  elements: [element("Regen"), element("Schirm")],
  ...o,
});

export const singleResponse = (): TreeResponse => treeResponse({ input: "Regen", word: "Regen", wordKey: "regen", status: "single", links: [], elements: [element("Regen")] });
