"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { loadBranches } from "@/lib/tree-fetch";
import type { Branch, BranchList, TreeSide } from "@/lib/tree-schema";
import { branchText, branchTitle, cardFontSize, formatMore, isFaint, linkChip, mergeBranches, remaining } from "@/lib/tree-view";

/** 오른쪽 가지(head) = 이 단어가 앞에 오는 합성어, 왼쪽 가지(tail) = 뒤에 오는 합성어. 카드를 누르면 같은 방향으로 계속 뻗는다. */

interface Page {
  items: Branch[];
  total: number;
  busy: boolean;
  error: string | null;
}

/**
 * 한 열(부모 카드의 한 쪽 가지들)의 불러오기 상태.
 * initial 이 있으면 그것이 첫 쪽(요소 카드는 /api/tree 가 이미 줬다), 없으면 마운트할 때 첫 쪽을 부른다.
 * alsoKey: 같은 요소의 다른 키들(쉼표로 구분). 첫 쪽과 같은 목록이 이어지도록 "더 보기"에도 함께 보낸다.
 */
function useBranchPages(key: string, alsoKey: string, side: TreeSide, initial?: BranchList) {
  const [page, setPage] = useState<Page>(() => ({ items: initial?.items ?? [], total: initial?.total ?? 0, busy: !initial, error: null }));
  const ctl = useRef<AbortController | null>(null);

  const fetchFrom = useCallback(
    (offset: number) => {
      ctl.current?.abort();
      const c = new AbortController();
      ctl.current = c;
      setPage((p) => ({ ...p, busy: true, error: null }));
      loadBranches(key, side, offset, alsoKey ? alsoKey.split(",") : [], c.signal).then(
        (res) => setPage((p) => ({ items: offset === 0 ? res.items : mergeBranches(p.items, res.items), total: res.total, busy: false, error: null })),
        (err) => {
          if (c.signal.aborted) return;
          setPage((p) => ({ ...p, busy: false, error: err instanceof Error ? err.message : "가지를 불러오지 못했어요." }));
        },
      );
    },
    [key, alsoKey, side],
  );

  useEffect(() => {
    if (!initial) fetchFrom(0); // initial 은 처음 렌더에서만 쓴다
    return () => ctl.current?.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchFrom]);

  return { ...page, next: () => fetchFrom(page.items.length) };
}

/**
 * 새로 펼쳐진 열(col)이 그것을 감싼 스크롤 영역들 밖이면 **세로로** 스크롤해서 보이게 한다 (가운데 카드와 다른 쪽은 그대로).
 * 열은 깊어질수록 안쪽 열의 스크롤(.tree-subscroll) 안에 들어 있으므로, 가장 가까운 스크롤 영역부터 바깥으로 차례로 맞춘다.
 * 영역에 다 들어가면 통째로 들이고, 영역보다 크면 누른 카드가 한가운데 오게 한다. 스크롤은 부드럽게 하고, 움직임 줄이기 설정이면 바로 옮긴다.
 * 가로는 건드리지 않는다: 한쪽 가지 전체가 영역 폭에 맞춰 줄어들기 때문에(useFitWidth) 가로로 넘치는 일이 없고, 누른 열도 옆으로 밀리지 않는다.
 */
function reveal(col: HTMLElement) {
  const card = col.closest<HTMLElement>(".tree-node")?.querySelector<HTMLElement>(":scope > .tree-card");
  if (!card) return;
  const calm = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const M = 16;
  const a = col.getBoundingClientRect();
  const c = card.getBoundingClientRect();
  // 스크롤하면 그 안의 열과 카드가 같이 움직이므로, 바깥 영역을 맞출 때는 이미 계산한 만큼 옮겨진 자리로 본다
  let top = a.top;
  let bottom = a.bottom;
  let cardMid = c.top + c.height / 2;
  for (let el = col.parentElement; el; el = el.parentElement) {
    const isSide = el.classList.contains("tree-scroll");
    if (!isSide && !el.classList.contains("tree-subscroll")) continue;
    const b = el.getBoundingClientRect();
    let dy = 0;
    if (bottom - top <= b.height - 2 * M) {
      if (bottom > b.bottom - M) dy = bottom - (b.bottom - M);
      else if (top < b.top + M) dy = top - (b.top + M);
    } else {
      dy = cardMid - (b.top + b.height / 2);
    }
    if (dy) {
      el.scrollBy({ top: dy, behavior: calm ? "auto" : "smooth" });
      top -= dy;
      bottom -= dy;
      cardMid -= dy;
    }
    if (isSide) break;
  }
}

interface ColumnProps {
  parentKey: string;
  side: TreeSide;
  also?: string[];
  initial?: BranchList;
  /** 가운데 카드에서 몇 단계 뻗은 열인가. 1 = 처음 뻗은 가지. 깊을수록 카드가 조금씩 작아진다 */
  level?: number;
}

export function BranchColumn({ parentKey, side, also = [], initial, level = 1 }: ColumnProps) {
  const { items, total, busy, error, next } = useBranchPages(parentKey, also.join(","), side, initial);
  const ref = useRef<HTMLUListElement>(null);
  const left = remaining(total, items.length);
  // 카드 크기의 기준: 열에서 가장 흔한 말의 빈도. 열은 빈도 순이라 첫 카드가 늘 최고이고, "더 보기"로 늘어나도 바뀌지 않는다
  const top = items[0]?.zipf ?? 0;

  // 펼쳐서 새로 생긴 열(initial 이 없는 열)은 첫 불러오기가 끝났을 때 한 번만 화면 안으로 들인다("더 보기"로 늘어날 때는 건드리지 않는다)
  const revealed = useRef(false);
  useEffect(() => {
    if (initial || busy || revealed.current || !ref.current) return;
    revealed.current = true;
    // 한쪽 가지가 폭에 맞춰 다시 줄어드는 것(useFitWidth, 다음 프레임)이 끝난 뒤의 크기로 맞추려고 두 프레임 뒤에 한다
    const el = ref.current;
    requestAnimationFrame(() => requestAnimationFrame(() => reveal(el))); // 그 사이에 접혀서 떨어진 열이면 reveal 이 아무것도 안 한다
  }, [initial, busy]);

  const dir = side === "head" ? "right" : "left";
  const list = (
    <ul ref={ref} className={`tree-col tree-${dir}${level > 1 ? " tree-subscroll" : ""}`}>
      {items.map((b) => (
        <BranchNode key={b.key} branch={b} side={side} columnTop={top} level={level} />
      ))}
      {busy && (
        <li className="tree-item tree-item-note">
          <span className="tree-note" role="status">
            불러오는 중<span className="dots" aria-hidden="true" />
          </span>
        </li>
      )}
      {error && (
        <li className="tree-item tree-item-note">
          <span className="tree-note tree-note-error" role="alert">
            {error}{" "}
            <button type="button" className="link-btn" onClick={next}>
              다시 시도
            </button>
          </span>
        </li>
      )}
      {left > 0 && !busy && !error && (
        <li className="tree-item tree-item-note">
          <button type="button" className="tree-more" onClick={next}>
            +{left}개 더
          </button>
        </li>
      )}
    </ul>
  );
  // 가지의 가지(2단계 이후)는 자기만의 스크롤을 가진다: 높이가 제한된 바깥 틀(.tree-sub) 안에서 목록이 따로 스크롤된다.
  // 부모 카드와 이어지는 가지선은 스크롤 영역 밖에 있어야 안 잘리므로 바깥 틀이 그린다.
  return level > 1 ? <div className={`tree-sub tree-sub-${dir}`}>{list}</div> : list;
}

function BranchNode({ branch, side, columnTop, level }: { branch: Branch; side: TreeSide; columnTop: number; level: number }) {
  const [open, setOpen] = useState(false);
  const below = branch.more[side];
  const chip = linkChip(branch.link);
  const canOpen = below > 0;

  return (
    <li className="tree-item">
      {chip && (
        <span className="tree-link" title="합성어 사이에 끼는 연결요소">
          {chip}
        </span>
      )}
      <div className="tree-node">
        <button
          type="button"
          className="tree-card"
          style={{ fontSize: cardFontSize(branch.zipf, columnTop, level) }}
          data-faint={isFaint(branch.zipf)}
          data-source={branch.source}
          data-leaf={!canOpen}
          aria-expanded={canOpen ? open : undefined}
          aria-label={canOpen ? `${branch.display}, 아래 가지 ${below}개 ${open ? "접기" : "펼치기"}` : branch.display}
          title={branchTitle(branch)}
          onClick={() => canOpen && setOpen((o) => !o)}
        >
          <span className="tree-card-top">
            <span className="tree-card-part">{branchText(side, branch.part)}</span>
            {canOpen && (
              // 펼쳤을 때 숫자 대신 "−" 를 보이되, 숫자 자리를 그대로 두어서 카드의 폭이 변하지 않게 한다(폭이 변하면 누른 카드의 가장자리가 어긋난다)
              <span className="tree-card-badge" aria-hidden="true" data-open={open}>
                <span className="tree-badge-n">{formatMore(below)}</span>
                <span className="tree-badge-minus">−</span>
              </span>
            )}
          </span>
          <span className="tree-card-word">{branch.display}</span>
        </button>
        {open && canOpen && <BranchColumn parentKey={branch.key} side={side} level={level + 1} />}
      </div>
    </li>
  );
}
