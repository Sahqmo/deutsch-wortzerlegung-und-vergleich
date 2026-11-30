"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { ROOT, isBright, isShrunk, listId, openTip, ownerOf, type GraphNode, type Note } from "@/lib/tree-graph";
import type { TreeElement } from "@/lib/tree-schema";
import { branchText, branchTitle, capitalizeFirst, cardFontSize, formatMore, isFaint, linkChip, shownFontSize, sideCaption } from "@/lib/tree-view";
import { TreeEngine } from "./treeEngine";
import { useTreeGraph } from "./useTreeGraph";

/**
 * 가지치기 트리 캔버스. 가운데에 입력 단어, 오른쪽으로는 그 단어가 앞에 오는 합성어, 왼쪽으로는 뒤에 오는 합성어가 신경망처럼 뻗는다.
 * 휠로 확대·축소하고, 휠 클릭(또는 빈 곳) 드래그로 이동한다. 카드를 누르면 그 카드에서 가지가 더 뻗고, 나머지 카드는 반투명해지며 작아진다(가운데 단어 제외).
 * 한 번에 한 갈래만 펼친다: 다른 갈래의 카드를 열면 먼저 열린 카드는 접힌다.
 * 카드의 위치와 카메라는 TreeEngine 이 매 프레임 DOM 에 직접 쓴다. 여기서는 카드의 모양과 눌렀을 때의 동작만 그린다.
 */
export function TreeCanvas({ element, tone, api, capitalize = true }: { element: TreeElement; tone: number; api?: string; capitalize?: boolean }) {
  const { state, graph, toggle, loadMore, clearFocus } = useTreeGraph(element, api);
  const [engine] = useState(() => new TreeEngine());
  const viewRef = useRef<HTMLDivElement>(null);
  const worldRef = useRef<HTMLDivElement>(null);
  /** 불러오기가 끝나면 화면에 들일 목록 id */
  const revealList = useRef<string | null>(null);
  const label = capitalize ? capitalizeFirst(element.text) : element.text; // 독일어 명사는 첫 글자 대문자, 영어 형태소(trans-, -ion)는 그대로
  const focus = state.focus;
  /** 열린 갈래의 끝 카드: 크기는 이것으로 정한다(빈 곳을 눌러 반투명이 풀려도 작은 카드는 작은 채) */
  const tip = openTip(state.open);

  useLayoutEffect(() => {
    const view = viewRef.current;
    const world = worldRef.current;
    if (!view || !world) return;
    engine.attach(view, world, clearFocus);
    return () => engine.detach();
  }, [engine, clearFocus]);

  // 그래프가 바뀔 때마다: 엔진에 알리고(그려지기 전에 제자리에 놓는다), 방금 펼친·더 불러온 가지가 다 들어왔으면 화면에 들인다
  useLayoutEffect(() => {
    engine.update(graph);
    const list = revealList.current;
    if (!list) return;
    const l = state.lists[list];
    if (l?.busy) return;
    revealList.current = null;
    if (!l) return; // 그 사이에 접혔다
    const owner = ownerOf(list);
    engine.reveal([owner, ...graph.nodes.filter((n) => n.parent === owner).map((n) => n.id)]);
  }, [engine, graph, state.lists]);

  const onCard = (node: GraphNode) => {
    if (node.side && !node.open) revealList.current = listId(node.id, node.side);
    toggle(node);
  };
  const onNote = (note: Note) => {
    revealList.current = note.list;
    loadMore(note);
  };

  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  const brightId = (id: string) => {
    const n = byId.get(id);
    return !n || isBright(n, focus);
  };
  const total = (side: "head" | "tail") => state.lists[listId(ROOT, side)]?.total ?? 0;

  return (
    <div
      ref={viewRef}
      className="tree-canvas"
      data-i={tone % 6}
      tabIndex={0}
      role="group"
      aria-label={`${label}의 가지 캔버스. 휠로 확대·축소, 휠 클릭 드래그로 이동, 화살표 키로 이동, 더하기·빼기 키로 확대·축소`}
    >
      <div ref={worldRef} className="tree-world">
        <svg className="tree-edges" width="1" height="1" aria-hidden="true">
          <defs>
            <marker id="tree-dot" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse">
              <circle cx="5" cy="5" r="3.6" className="tree-dot" />
            </marker>
          </defs>
          {graph.edges.map((e) => (
            <path
              key={e.id}
              ref={engine.edgeRef(e.id)}
              className="tree-edge"
              data-dashed={e.dashed}
              data-dim={!brightId(e.to)}
              markerEnd={e.dashed ? undefined : "url(#tree-dot)"}
            />
          ))}
        </svg>

        {graph.edges
          .filter((e) => e.link)
          .map((e) => (
            <span key={e.id} ref={engine.chipRef(e.id)} className="tree-glink" data-dim={!brightId(e.to)} title="합성어 사이에 끼는 연결요소">
              {linkChip(e.link)}
            </span>
          ))}

        {graph.nodes.map((n) => {
          const dim = !isBright(n, focus);
          if (n.kind === "root") {
            return (
              <div key={n.id} ref={engine.nodeRef(n.id)} className="tree-gnode" data-node={n.id} data-kind="root">
                <div className="tree-gnode-body">
                  <div className="tree-center-card" data-known={element.known}>
                    {label}
                  </div>
                  <p className="tree-center-meta">{element.known ? `빈도 지수 ${element.zipf.toFixed(1)}` : "사전·말뭉치에 없는 단어"}</p>
                </div>
              </div>
            );
          }
          if (n.kind === "branch" && n.branch && n.side) {
            const b = n.branch;
            const below = b.more[n.side];
            const canOpen = below > 0;
            return (
              <div key={n.id} ref={engine.nodeRef(n.id)} className="tree-gnode" data-node={n.id} data-kind="branch" data-side={n.side} data-dim={dim}>
                <div className="tree-gnode-body">
                  <button
                    type="button"
                    className="tree-card"
                    style={{ fontSize: shownFontSize(cardFontSize(b.zipf, n.columnTop ?? 0, n.level), isShrunk(n, tip)) }}
                    data-faint={isFaint(b.zipf)}
                    data-source={b.source}
                    data-leaf={!canOpen}
                    aria-expanded={canOpen ? Boolean(n.open) : undefined}
                    aria-label={canOpen ? `${b.display}, 아래 가지 ${below}개 ${n.open ? "접기" : "펼치기"}` : b.display}
                    title={branchTitle(b)}
                    onClick={() => canOpen && onCard(n)}
                  >
                    <span className="tree-card-top">
                      <span className="tree-card-part">{branchText(n.side, b.part)}</span>
                      {canOpen && (
                        // 펼쳤을 때 숫자 대신 "−" 를 보이되, 숫자 자리를 그대로 두어서 카드의 폭이 변하지 않게 한다
                        <span className="tree-card-badge" aria-hidden="true" data-open={Boolean(n.open)}>
                          <span className="tree-badge-n">{formatMore(below)}</span>
                          <span className="tree-badge-minus">−</span>
                        </span>
                      )}
                    </span>
                    <span className="tree-card-word">{b.display}</span>
                  </button>
                </div>
              </div>
            );
          }
          const note = n.note;
          if (!note) return null;
          return (
            <div key={n.id} ref={engine.nodeRef(n.id)} className="tree-gnode" data-node={n.id} data-kind="note" data-side={n.side} data-dim={dim}>
              <div className="tree-gnode-body">
                {note.kind === "more" && (
                  <button type="button" className="tree-more" onClick={() => onNote(note)}>
                    +{note.left}개 더
                  </button>
                )}
                {note.kind === "busy" && (
                  <span className="tree-note" role="status">
                    불러오는 중<span className="dots" aria-hidden="true" />
                  </span>
                )}
                {note.kind === "error" && (
                  <span className="tree-note tree-note-error" role="alert">
                    {note.message}{" "}
                    <button type="button" className="link-btn" onClick={() => onNote(note)}>
                      다시 시도
                    </button>
                  </span>
                )}
                {note.kind === "empty" && <p className="tree-empty">{note.message}</p>}
              </div>
            </div>
          );
        })}
      </div>

      <p className="tree-caption tree-caption-left">
        {sideCaption("tail", label)} <b>{total("tail")}</b>
      </p>
      <p className="tree-caption tree-caption-right">
        {sideCaption("head", label)} <b>{total("head")}</b>
      </p>

      <div className="tree-ctl" role="group" aria-label="화면 조작">
        <button type="button" onClick={() => engine.zoomBy(1.25)} aria-label="확대" title="확대 (+)">
          +
        </button>
        <button type="button" onClick={() => engine.zoomBy(0.8)} aria-label="축소" title="축소 (−)">
          −
        </button>
        <button type="button" onClick={() => engine.fit()} title="전체가 보이게 맞추고 가운데 단어를 화면 가운데로 (0)">
          맞춤
        </button>
      </div>
    </div>
  );
}
