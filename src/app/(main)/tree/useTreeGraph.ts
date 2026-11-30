"use client";

import { useCallback, useEffect, useMemo, useReducer, useRef } from "react";
import { alsoKeys, loadBranches } from "@/lib/tree-fetch";
import { ROOT, deriveGraph, graphReducer, initialState, listId, ownerOf, type Graph, type GraphNode, type GraphState, type Note } from "@/lib/tree-graph";
import type { TreeElement, TreeSide } from "@/lib/tree-schema";

const EMPTY_TEXT: Record<TreeSide, string> = {
  head: "이 단어로 시작하는 합성어를 찾지 못했어요.",
  tail: "이 단어로 끝나는 합성어를 찾지 못했어요.",
};

export interface TreeGraphApi {
  state: GraphState;
  graph: Graph;
  /** 가지 카드를 누를 때: 닫혀 있으면 펼치고(아래 가지를 불러온다), 열려 있으면 접는다 */
  toggle: (node: GraphNode) => void;
  /** "+N개 더" · "다시 시도" */
  loadMore: (note: Note) => void;
  /** 빈 곳을 눌렀을 때: 반투명을 풀고 모두 또렷하게 */
  clearFocus: () => void;
}

/** 한 요소의 트리 상태(어디가 펼쳐졌고 가지가 어디까지 불러와졌는가)와 그 불러오기. 요소가 바뀌면 이 훅을 쓰는 쪽을 key 로 새로 만든다 */
/** api: 가지를 불러올 API (독일어 /api/tree, 영어 /api/tree-en) */
export function useTreeGraph(element: TreeElement, api = "/api/tree"): TreeGraphApi {
  const [state, dispatch] = useReducer(graphReducer, element, (el) => initialState(el.head, el.tail));
  const inflight = useRef(new Map<string, AbortController>());

  useEffect(() => {
    const map = inflight.current;
    return () => {
      map.forEach((c) => c.abort());
      map.clear();
    };
  }, []);

  const load = useCallback((list: string, key: string, side: TreeSide, offset: number, also: string[]) => {
    inflight.current.get(list)?.abort();
    const c = new AbortController();
    inflight.current.set(list, c);
    dispatch({ type: "busy", list });
    loadBranches(key, side, offset, also, c.signal, api).then(
      (res) => dispatch({ type: "page", list, offset, items: res.items, total: res.total }),
      (err) => {
        if (c.signal.aborted) return;
        dispatch({ type: "fail", list, message: err instanceof Error ? err.message : "가지를 불러오지 못했어요." });
      },
    );
  }, [api]);

  const toggle = useCallback(
    (node: GraphNode) => {
      if (node.kind !== "branch" || !node.branch || !node.side) return;
      if (node.open) {
        // 접히는 카드 아래에서 아직 오는 중인 응답은 버린다
        inflight.current.forEach((c, list) => {
          const owner = ownerOf(list);
          if (owner === node.id || owner.startsWith(`${node.id}/`)) {
            c.abort();
            inflight.current.delete(list);
          }
        });
        dispatch({ type: "close", id: node.id });
      } else {
        // 다른 갈래는 접히므로(graphReducer 의 open) 거기서 아직 오는 중인 응답도 버린다. 이 카드의 조상 목록은 그대로
        inflight.current.forEach((c, list) => {
          const owner = ownerOf(list);
          if (owner !== ROOT && owner !== node.id && !node.id.startsWith(`${owner}/`)) {
            c.abort();
            inflight.current.delete(list);
          }
        });
        dispatch({ type: "open", id: node.id, side: node.side });
        load(listId(node.id, node.side), node.branch.key, node.side, 0, []);
      }
    },
    [load],
  );

  const loadMore = useCallback((note: Note) => load(note.list, note.key, note.side, note.offset, note.also), [load]);
  const clearFocus = useCallback(() => dispatch({ type: "focus", id: null }), []);

  const also = useMemo(() => alsoKeys(element), [element]);
  const graph = useMemo(() => deriveGraph(state, { key: element.key, also, empty: EMPTY_TEXT }), [state, element.key, also]);

  return { state, graph, toggle, loadMore, clearFocus };
}
