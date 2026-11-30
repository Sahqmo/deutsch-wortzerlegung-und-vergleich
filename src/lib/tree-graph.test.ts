import { describe, expect, it } from "vitest";
import { ROOT, childId, deriveGraph, graphReducer, initialState, isBright, isShrunk, listId, openTip, ownerOf, parentOf, type GraphRoot, type GraphState } from "./tree-graph";
import type { Branch, BranchList } from "./tree-schema";

const branch = (key: string, zipf = 3, more = { head: 2, tail: 0 }): Branch => ({
  key,
  display: key.charAt(0).toUpperCase() + key.slice(1),
  part: key,
  link: "",
  via: "lemma",
  source: "wiktionary",
  zipf,
  more,
});
const list = (keys: string[], total = keys.length): BranchList => ({ total, offset: 0, items: keys.map((k, i) => branch(k, 4 - i * 0.2)) });

const ROOT_INFO: GraphRoot = { key: "regen", also: [], empty: { head: "앞 없음", tail: "뒤 없음" } };
const fresh = () => initialState(list(["schirm", "wasser"], 12), list(["acid"]));
const ids = (s: GraphState) => deriveGraph(s, ROOT_INFO).nodes.map((n) => n.id);

describe("id", () => {
  it("카드 id 는 가운데에서의 길이고 부모·목록 id 를 거꾸로 알 수 있다", () => {
    const a = childId(ROOT, "head", "schirm");
    const b = childId(a, "head", "dach");
    expect(a).toBe("head:schirm");
    expect(b).toBe("head:schirm/dach");
    expect(parentOf(b)).toBe(a);
    expect(parentOf(a)).toBe(ROOT);
    expect(ownerOf(listId(b, "head"))).toBe(b);
    expect(ownerOf(listId(ROOT, "tail"))).toBe(ROOT);
    expect(childId(ROOT, "tail", "schirm")).not.toBe(a);
  });
});

describe("deriveGraph", () => {
  it("가운데 카드와 양쪽 첫 가지, '+N개 더' 안내를 부모 먼저 순서로 뽑는다", () => {
    const g = deriveGraph(fresh(), ROOT_INFO);
    expect(g.nodes.map((n) => n.id)).toEqual(["root", "head:schirm", "head:wasser", "root|head#note", "tail:acid"]);
    const more = g.nodes.find((n) => n.kind === "note")!;
    expect(more.note).toMatchObject({ kind: "more", left: 10, offset: 2, side: "head", key: "regen" });
    expect(g.edges.map((e) => `${e.from}>${e.to}`)).toEqual(["root>head:schirm", "root>head:wasser", "root>root|head#note", "root>tail:acid"]);
    expect(g.edges.find((e) => e.to.endsWith("#note"))!.dashed).toBe(true);
    // 부모가 항상 자식보다 먼저
    g.nodes.forEach((n, i) => n.parent && expect(g.nodes.findIndex((p) => p.id === n.parent)).toBeLessThan(i));
  });

  it("열의 첫 카드의 빈도가 카드 크기의 기준(columnTop)이고, 첫 카드의 weight 가 가장 크다", () => {
    const g = deriveGraph(fresh(), ROOT_INFO);
    const [a, b] = g.nodes.filter((n) => n.kind === "branch" && n.side === "head");
    expect(a.columnTop).toBeCloseTo(4);
    expect(b.columnTop).toBeCloseTo(4);
    expect(a.weight).toBeGreaterThan(b.weight);
    expect(a.level).toBe(1);
  });

  it("양쪽 다 비면 안내(empty)를 한 쪽마다 하나 놓는다. 한쪽만 비어도 그쪽만", () => {
    const g = deriveGraph(initialState(list([]), list(["a"])), ROOT_INFO);
    const note = g.nodes.find((n) => n.kind === "note")!;
    expect(note.note).toMatchObject({ kind: "empty", message: "앞 없음" });
    expect(g.nodes.filter((n) => n.kind === "note")).toHaveLength(1);
  });

  it("펼친 카드의 가지는 한 단계 더 깊은 카드로 이어진다", () => {
    let s = fresh();
    s = graphReducer(s, { type: "open", id: "head:schirm", side: "head" });
    s = graphReducer(s, { type: "page", list: listId("head:schirm", "head"), offset: 0, items: [branch("dach", 3, { head: 0, tail: 0 })], total: 1 });
    const g = deriveGraph(s, ROOT_INFO);
    const child = g.nodes.find((n) => n.id === "head:schirm/dach")!;
    expect(child).toMatchObject({ parent: "head:schirm", level: 2, side: "head" });
    expect(ids(s).indexOf("head:schirm")).toBeLessThan(ids(s).indexOf("head:schirm/dach"));
  });
});

describe("graphReducer", () => {
  it("펼치면 그 카드가 focus, 불러오는 중 안내가 생기고, 응답이 오면 가지로 바뀐다", () => {
    let s = graphReducer(fresh(), { type: "open", id: "head:schirm", side: "head" });
    expect(s.focus).toBe("head:schirm");
    expect(deriveGraph(s, ROOT_INFO).nodes.find((n) => n.id === `${listId("head:schirm", "head")}#note`)?.note?.kind).toBe("busy");
    s = graphReducer(s, { type: "page", list: listId("head:schirm", "head"), offset: 0, items: [branch("dach"), branch("hülle")], total: 2 });
    const g = deriveGraph(s, ROOT_INFO);
    expect(g.nodes.filter((n) => n.parent === "head:schirm").map((n) => n.id)).toEqual(["head:schirm/dach", "head:schirm/hülle"]);
  });

  it("접으면 그 아래 가지(손자까지)와 열림 표시가 전부 사라지고 focus 는 부모로 돌아간다", () => {
    let s = fresh();
    s = graphReducer(s, { type: "open", id: "head:schirm", side: "head" });
    s = graphReducer(s, { type: "page", list: listId("head:schirm", "head"), offset: 0, items: [branch("dach")], total: 1 });
    s = graphReducer(s, { type: "open", id: "head:schirm/dach", side: "head" });
    expect(s.focus).toBe("head:schirm/dach");
    s = graphReducer(s, { type: "close", id: "head:schirm/dach" });
    expect(s.focus).toBe("head:schirm");
    expect(s.open).toEqual({ "head:schirm": true });
    s = graphReducer(s, { type: "close", id: "head:schirm" });
    expect(s.focus).toBeNull();
    expect(s.open).toEqual({});
    expect(Object.keys(s.lists).sort()).toEqual([listId(ROOT, "head"), listId(ROOT, "tail")]);
  });

  it("다른 갈래의 카드를 열면 먼저 열린 카드는 그 아래 가지째 접히고, 지금 연 카드의 조상은 열린 채 남는다", () => {
    let s = initialState(list(["schirm", "dach"]), list([]));
    s = graphReducer(s, { type: "open", id: "head:schirm", side: "head" });
    s = graphReducer(s, { type: "page", list: listId("head:schirm", "head"), offset: 0, items: [branch("stand"), branch("hut")], total: 2 });
    s = graphReducer(s, { type: "open", id: "head:schirm/stand", side: "head" });
    // 자식(stand)을 열면 부모(schirm)는 열린 채
    expect(s.open).toEqual({ "head:schirm": true, "head:schirm/stand": true });
    // 형제(hut)를 열면 stand 만 접힌다
    s = graphReducer(s, { type: "open", id: "head:schirm/hut", side: "head" });
    expect(s.open).toEqual({ "head:schirm": true, "head:schirm/hut": true });
    expect(s.lists[listId("head:schirm/stand", "head")]).toBeUndefined();
    // 다른 갈래(dach)를 열면 schirm 갈래 전체가 접힌다
    s = graphReducer(s, { type: "open", id: "head:dach", side: "head" });
    expect(s.open).toEqual({ "head:dach": true });
    expect(Object.keys(s.lists).sort()).toEqual([listId("head:dach", "head"), listId(ROOT, "head"), listId(ROOT, "tail")].sort());
  });

  it("'wasser' 를 접어도 이름이 비슷한 'wassersport' 아래는 건드리지 않는다", () => {
    let s = initialState(list(["wasser", "wassersport"]), list([]));
    s = graphReducer(s, { type: "open", id: "head:wasser", side: "head" });
    s = graphReducer(s, { type: "open", id: "head:wassersport", side: "head" });
    s = graphReducer(s, { type: "close", id: "head:wasser" });
    expect(s.open).toEqual({ "head:wassersport": true });
    expect(s.lists[listId("head:wassersport", "head")]).toBeDefined();
  });

  it("다음 쪽은 이어 붙이고(중복 제외), 접힌 카드의 늦은 응답은 무시한다", () => {
    let s = fresh();
    s = graphReducer(s, { type: "busy", list: listId(ROOT, "head") });
    expect(s.lists[listId(ROOT, "head")].busy).toBe(true);
    s = graphReducer(s, { type: "page", list: listId(ROOT, "head"), offset: 2, items: [branch("wasser"), branch("regal")], total: 12 });
    expect(s.lists[listId(ROOT, "head")].items.map((b) => b.key)).toEqual(["schirm", "wasser", "regal"]);
    expect(s.lists[listId(ROOT, "head")].busy).toBe(false);
    const same = graphReducer(s, { type: "page", list: "head:gone|head", offset: 0, items: [], total: 0 });
    expect(same).toBe(s);
  });

  it("실패하면 오류 안내가 생기고 '다시 시도'(busy)하면 오류가 지워진다", () => {
    let s = graphReducer(fresh(), { type: "fail", list: listId(ROOT, "head"), message: "연결 실패" });
    expect(deriveGraph(s, ROOT_INFO).nodes.find((n) => n.note?.kind === "error")?.note?.message).toBe("연결 실패");
    s = graphReducer(s, { type: "busy", list: listId(ROOT, "head") });
    expect(s.lists[listId(ROOT, "head")].error).toBeNull();
  });

  it("focus 를 비우면 다시 모두 또렷해진다", () => {
    let s = graphReducer(fresh(), { type: "open", id: "head:schirm", side: "head" });
    s = graphReducer(s, { type: "focus", id: null });
    expect(s.focus).toBeNull();
    expect(graphReducer(s, { type: "focus", id: null })).toBe(s);
  });
});

describe("isBright", () => {
  const node = (id: string, parent: string | null, kind: "root" | "branch" | "note" = "branch") => ({ id, parent, kind });

  it("focus 가 없으면 전부 또렷하다", () => {
    expect(isBright(node("head:a", ROOT), null)).toBe(true);
  });

  it("focus 가 있으면 가운데 카드·focus 카드·그 자식만 또렷하다. 가운데 카드는 절대 반투명해지지 않는다", () => {
    const focus = "head:schirm";
    expect(isBright(node(ROOT, null, "root"), focus)).toBe(true);
    expect(isBright(node("head:schirm", ROOT), focus)).toBe(true);
    expect(isBright(node("head:schirm/dach", "head:schirm"), focus)).toBe(true);
    expect(isBright(node("head:schirm|head#note", "head:schirm", "note"), focus)).toBe(true);
    expect(isBright(node("head:wasser", ROOT), focus)).toBe(false);
    expect(isBright(node("tail:acid", ROOT), focus)).toBe(false);
    expect(isBright(node("head:schirm/dach/x", "head:schirm/dach"), focus)).toBe(false);
  });
});

describe("openTip · isShrunk", () => {
  const node = (id: string, parent: string | null, kind: "root" | "branch" | "note" = "branch") => ({ id, parent, kind });

  it("열린 갈래의 끝 카드는 가장 깊이 열린 카드다", () => {
    expect(openTip({})).toBeNull();
    expect(openTip({ "head:schirm": true, "head:schirm/stand": true })).toBe("head:schirm/stand");
  });

  it("열린 카드가 없으면 아무것도 작아지지 않고, 있으면 가운데 카드·끝 카드·그 자식만 원래 크기다", () => {
    expect(isShrunk(node("head:a", ROOT), null)).toBe(false);
    const tip = "head:schirm";
    expect(isShrunk(node(ROOT, null, "root"), tip)).toBe(false);
    expect(isShrunk(node("head:schirm", ROOT), tip)).toBe(false);
    expect(isShrunk(node("head:schirm/dach", "head:schirm"), tip)).toBe(false);
    expect(isShrunk(node("head:wasser", ROOT), tip)).toBe(true);
    expect(isShrunk(node("tail:acid", ROOT), tip)).toBe(true);
  });

  it("빈 곳을 눌러 focus 를 비워도 열린 카드는 그대로라 작은 카드는 작은 채다", () => {
    let s = fresh();
    s = graphReducer(s, { type: "open", id: "head:schirm", side: "head" });
    s = graphReducer(s, { type: "focus", id: null });
    expect(isShrunk(node("head:wasser", ROOT), openTip(s.open))).toBe(true);
  });
});
