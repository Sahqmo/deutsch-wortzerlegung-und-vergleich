import type { Branch, BranchList, TreeSide } from "./tree-schema";
import { mergeBranches, relativeFrequency, remaining } from "./tree-view";

/**
 * 가지치기 트리 캔버스의 데이터: 어떤 카드가 펼쳐져 있고 각 가지 목록이 어디까지 불러와졌는지(상태)를 들고 있다가,
 * 거기서 화면에 놓을 카드(노드)와 선(엣지)의 목록을 뽑는다. 화면(React·DOM)과 분리해 테스트한다. 화면은 src/app/(main)/tree/
 */

/** 가운데 단어 카드의 id */
export const ROOT = "root";

/** 한 카드의 한 쪽 가지 목록의 불러오기 상태 */
export interface ListState {
  items: Branch[];
  total: number;
  busy: boolean;
  error: string | null;
}

export interface GraphState {
  /** 목록 id(listId) → 상태. 펼쳐진 카드마다 하나, 가운데 카드는 양쪽 둘 */
  lists: Record<string, ListState>;
  /** 펼쳐진 카드 id */
  open: Record<string, true>;
  /** 마지막으로 펼친(또는 접은 뒤의 맥락이 되는) 카드. 이 카드와 그 자식만 또렷하고 나머지는 반투명. null 이면 모두 또렷 */
  focus: string | null;
}

/** 목록 id = 부모 카드 id + 방향. 한 카드는 자기 방향으로만 뻗으므로 카드마다 목록은 하나다 */
export const listId = (owner: string, side: TreeSide) => `${owner}|${side}`;

/** 카드 id = 가운데에서 이 카드까지의 길. 같은 말이 다른 길에 나와도 서로 다른 카드다 */
export const childId = (owner: string, side: TreeSide, key: string) => (owner === ROOT ? `${side}:${key}` : `${owner}/${key}`);

export const parentOf = (id: string) => {
  const i = id.lastIndexOf("/");
  return i < 0 ? ROOT : id.slice(0, i);
};

/** 목록 id 의 주인 카드 id */
export const ownerOf = (list: string) => list.slice(0, list.lastIndexOf("|"));

const isUnder = (id: string, ancestor: string) => id === ancestor || id.startsWith(`${ancestor}/`);

export function initialState(head: BranchList, tail: BranchList): GraphState {
  const of = (l: BranchList): ListState => ({ items: l.items, total: l.total, busy: false, error: null });
  return { lists: { [listId(ROOT, "head")]: of(head), [listId(ROOT, "tail")]: of(tail) }, open: {}, focus: null };
}

export type GraphAction =
  | { type: "open"; id: string; side: TreeSide }
  | { type: "close"; id: string }
  | { type: "busy"; list: string }
  | { type: "page"; list: string; offset: number; items: Branch[]; total: number }
  | { type: "fail"; list: string; message: string }
  | { type: "focus"; id: string | null };

export function graphReducer(state: GraphState, action: GraphAction): GraphState {
  switch (action.type) {
    case "open": {
      // 한 번에 한 갈래만 펼친다: 새로 여는 카드의 조상(가운데에서 이 카드까지의 길)만 열어 두고, 다른 갈래에서 열려 있던 카드는 그 아래 가지째 접는다
      const keep = (owner: string) => owner === ROOT || isUnder(action.id, owner);
      const open = Object.fromEntries(Object.entries(state.open).filter(([id]) => keep(id))) as Record<string, true>;
      const lists = Object.fromEntries(Object.entries(state.lists).filter(([l]) => keep(ownerOf(l))));
      const list = listId(action.id, action.side);
      return {
        lists: { ...lists, [list]: lists[list] ?? { items: [], total: 0, busy: true, error: null } },
        open: { ...open, [action.id]: true },
        focus: action.id,
      };
    }
    case "close": {
      // 접으면 그 아래 가지는 모두 버린다(다시 펼치면 새로 불러온다)
      const open = Object.fromEntries(Object.entries(state.open).filter(([id]) => !isUnder(id, action.id))) as Record<string, true>;
      const lists = Object.fromEntries(Object.entries(state.lists).filter(([l]) => !isUnder(ownerOf(l), action.id)));
      const parent = parentOf(action.id);
      return { lists, open, focus: parent === ROOT ? null : parent };
    }
    case "busy": {
      const l = state.lists[action.list];
      return l ? { ...state, lists: { ...state.lists, [action.list]: { ...l, busy: true, error: null } } } : state;
    }
    case "page": {
      const l = state.lists[action.list];
      if (!l) return state; // 그 사이에 접힌 카드의 응답
      const items = action.offset === 0 ? action.items : mergeBranches(l.items, action.items);
      return { ...state, lists: { ...state.lists, [action.list]: { items, total: action.total, busy: false, error: null } } };
    }
    case "fail": {
      const l = state.lists[action.list];
      return l ? { ...state, lists: { ...state.lists, [action.list]: { ...l, busy: false, error: action.message } } } : state;
    }
    case "focus":
      return state.focus === action.id ? state : { ...state, focus: action.id };
  }
}

export type NoteKind = "busy" | "error" | "more" | "empty";

/** 카드에 딸린 안내(불러오는 중 · 오류 · "+N개 더" · 비어 있음). 가지처럼 부모에 이어져 놓인다 */
export interface Note {
  kind: NoteKind;
  list: string;
  /** 이 목록의 주인 카드의 인덱스 키와 함께 조회할 다른 키들, 방향, 이미 불러온 개수 — "더 보기"·다시 시도에 쓴다 */
  key: string;
  also: string[];
  side: TreeSide;
  offset: number;
  /** 아직 안 보인 개수 */
  left: number;
  message?: string;
}

export interface GraphNode {
  id: string;
  kind: "root" | "branch" | "note";
  parent: string | null;
  side: TreeSide | null;
  /** 가운데 카드 = 0, 처음 뻗은 가지 = 1 … */
  level: number;
  /** 형제 중 순서 / 형제 수 (처음 부채꼴로 펼치는 데 쓴다) */
  index: number;
  count: number;
  /** 0~1: 열에서의 상대 빈도(relativeFrequency). 클수록 부모에 가깝게 놓인다 */
  weight: number;
  branch?: Branch;
  /** 열의 첫 카드의 빈도(카드 크기의 기준) */
  columnTop?: number;
  open?: boolean;
  note?: Note;
}

export interface GraphEdge {
  id: string;
  from: string;
  to: string;
  /** 연결요소(s, n …). 없으면 빈 문자열 */
  link: string;
  /** 안내 카드로 이어지는 선은 점선 */
  dashed: boolean;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface GraphRoot {
  key: string;
  also: string[];
  /** 가운데 카드의 한쪽 가지가 하나도 없을 때의 안내 */
  empty: Record<TreeSide, string>;
}

/** 부모가 항상 자식보다 앞에 오는 순서로 카드와 선을 뽑는다 */
export function deriveGraph(state: GraphState, root: GraphRoot): Graph {
  const nodes: GraphNode[] = [{ id: ROOT, kind: "root", parent: null, side: null, level: 0, index: 0, count: 1, weight: 1 }];
  const edges: GraphEdge[] = [];

  const walk = (owner: string, key: string, also: string[], side: TreeSide, level: number) => {
    const lid = listId(owner, side);
    const list = state.lists[lid];
    if (!list) return;
    const count = list.items.length;
    const top = list.items[0]?.zipf ?? 0;

    list.items.forEach((b, index) => {
      const id = childId(owner, side, b.key);
      const open = Boolean(state.open[id]);
      nodes.push({ id, kind: "branch", parent: owner, side, level, index, count: count + 1, weight: relativeFrequency(b.zipf, top), branch: b, columnTop: top, open });
      edges.push({ id: `${owner}>${id}`, from: owner, to: id, link: b.link, dashed: false });
      if (open) walk(id, b.key, [], side, level + 1);
    });

    const left = remaining(list.total, count);
    const kind: NoteKind | null = list.busy ? "busy" : list.error ? "error" : left > 0 ? "more" : count === 0 && owner === ROOT ? "empty" : null;
    if (kind) {
      const id = `${lid}#note`;
      const message = kind === "error" ? (list.error ?? undefined) : kind === "empty" ? root.empty[side] : undefined;
      nodes.push({
        id,
        kind: "note",
        parent: owner,
        side,
        level,
        index: count,
        count: count + 1,
        weight: 0.2,
        note: { kind, list: lid, key, also, side, offset: count, left, message },
      });
      edges.push({ id: `${owner}>${id}`, from: owner, to: id, link: "", dashed: true });
    }
  };

  walk(ROOT, root.key, root.also, "head", 1);
  walk(ROOT, root.key, root.also, "tail", 1);
  return { nodes, edges };
}

/** 지금 펼쳐진 갈래의 끝 카드(가장 깊이 열린 카드). 한 번에 한 갈래만 열리므로 열린 카드들은 가운데에서 이어진 한 줄이다. 없으면 null */
export function openTip(open: Record<string, true>): string | null {
  let tip: string | null = null;
  for (const id of Object.keys(open)) if (tip === null || id.length > tip.length) tip = id;
  return tip;
}

/**
 * 작게 보일 카드: 열린 카드가 있으면, 가운데 카드와 열린 갈래의 끝 카드(tip)·그 자식을 뺀 나머지.
 * 반투명(isBright, focus)과 달리 빈 곳을 눌러도 풀리지 않고, 카드를 접어야 원래 크기로 돌아온다.
 */
export function isShrunk(node: Pick<GraphNode, "id" | "kind" | "parent">, tip: string | null): boolean {
  if (node.kind === "root" || tip === null) return false;
  return node.id !== tip && node.parent !== tip;
}

/**
 * 또렷하게 보일 카드: 가운데 카드는 늘, 그리고 펼친 카드(focus)와 그 자식들. 나머지는 반투명.
 * focus 가 없으면(아직 아무것도 안 펼쳤거나 다 접었을 때) 전부 또렷하다.
 */
export function isBright(node: Pick<GraphNode, "id" | "kind" | "parent">, focus: string | null): boolean {
  if (node.kind === "root" || focus === null) return true;
  return node.id === focus || node.parent === focus;
}
