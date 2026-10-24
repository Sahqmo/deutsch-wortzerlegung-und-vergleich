"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { loadBranches } from "@/lib/tree-fetch";
import type { Branch, BranchList, TreeSide } from "@/lib/tree-schema";
import { branchText, branchTitle, cardFontRem, formatMore, isFaint, linkChip, mergeBranches, remaining } from "@/lib/tree-view";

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

/** 새로 펼쳐진 열이 가로 스크롤 영역 밖이면 가로로만 밀어서 보이게 한다 (세로 스크롤은 건드리지 않는다) */
function revealX(el: HTMLElement) {
  const box = el.closest<HTMLElement>(".tree-scroll");
  if (!box) return;
  const a = el.getBoundingClientRect();
  const b = box.getBoundingClientRect();
  if (a.right > b.right) box.scrollLeft += Math.min(a.right - b.right, a.left - b.left) + 16;
  else if (a.left < b.left) box.scrollLeft -= Math.min(b.left - a.left, b.right - a.right) + 16;
}

interface ColumnProps {
  parentKey: string;
  side: TreeSide;
  also?: string[];
  initial?: BranchList;
}

export function BranchColumn({ parentKey, side, also = [], initial }: ColumnProps) {
  const { items, total, busy, error, next } = useBranchPages(parentKey, also.join(","), side, initial);
  const ref = useRef<HTMLUListElement>(null);
  const left = remaining(total, items.length);

  // 펼쳐서 새로 생긴 열(initial 이 없는 열)은 불러오기가 끝났을 때 화면 안으로 들인다
  useEffect(() => {
    if (!initial && !busy && ref.current) revealX(ref.current);
  }, [initial, busy, items.length]);

  return (
    <ul ref={ref} className={`tree-col ${side === "head" ? "tree-right" : "tree-left"}`}>
      {items.map((b) => (
        <BranchNode key={b.key} branch={b} side={side} />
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
}

function BranchNode({ branch, side }: { branch: Branch; side: TreeSide }) {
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
          style={{ fontSize: `${cardFontRem(branch.zipf)}rem` }}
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
              <span className="tree-card-badge" aria-hidden="true">
                {open ? "−" : formatMore(below)}
              </span>
            )}
          </span>
          <span className="tree-card-word">{branch.display}</span>
        </button>
        {open && canOpen && <BranchColumn parentKey={branch.key} side={side} />}
      </div>
    </li>
  );
}
