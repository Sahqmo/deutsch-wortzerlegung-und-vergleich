"use client";

import { useEffect, useRef, useState } from "react";
import { alsoKeys } from "@/lib/tree-fetch";
import type { TreeElement, TreeResponse, TreeSide } from "@/lib/tree-schema";
import { capitalizeFirst, linkChip, sideCaption } from "@/lib/tree-view";
import { BranchColumn } from "./TreeBranches";

const SIDE_INFO: Record<TreeSide, { dir: "left" | "right"; empty: string }> = {
  head: { dir: "right", empty: "이 단어로 시작하는 합성어를 찾지 못했어요." },
  tail: { dir: "left", empty: "이 단어로 끝나는 합성어를 찾지 못했어요." },
};

/** 요소 하나의 좌우 트리. 가운데가 요소 카드, 오른쪽은 이 요소가 앞에 오는 말, 왼쪽은 뒤에 오는 말 */
function TreePanel({ element, tone }: { element: TreeElement; tone: number }) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const centerRef = useRef<HTMLDivElement>(null);
  const label = capitalizeFirst(element.text);

  // 처음엔 가운데 카드가 가로 스크롤 영역의 한가운데에 오게 한다
  useEffect(() => {
    const box = scrollRef.current;
    const center = centerRef.current;
    if (box && center) box.scrollLeft = center.offsetLeft - (box.clientWidth - center.offsetWidth) / 2;
  }, []);

  const side = (s: TreeSide) => {
    const list = element[s];
    const info = SIDE_INFO[s];
    return (
      <div className={`tree-side tree-side-${info.dir}`}>
        <p className="tree-caption">
          {sideCaption(s, label)} <b>{list.total}</b>
        </p>
        {list.total > 0 ? <BranchColumn parentKey={element.key} also={alsoKeys(element)} side={s} initial={list} /> : <p className="tree-empty">{info.empty}</p>}
      </div>
    );
  };

  return (
    <div className="tree-scroll" ref={scrollRef}>
      <div className="tree-panel" data-i={tone % 6}>
        {side("tail")}
        <div className="tree-center" ref={centerRef}>
          <div className="tree-center-card" data-known={element.known}>
            {label}
          </div>
          <p className="tree-center-meta">{element.known ? `빈도 지수 ${element.zipf.toFixed(1)}` : "사전·말뭉치에 없는 단어"}</p>
        </div>
        {side("head")}
      </div>
    </div>
  );
}

export function TreeView({ data, onAgain, onSearch }: { data: TreeResponse; onAgain: () => void; onSearch: (word: string) => void }) {
  const [active, setActive] = useState(0);
  const [word, setWord] = useState("");
  const element = data.elements[active] ?? data.elements[0];
  const multi = data.elements.length > 1;
  const nothing = data.elements.every((e) => !e.known);

  return (
    <section className="screen tree-view" aria-label={`${data.word}의 가지치기 트리`}>
      <div className="tree-head">
        <p className="eyebrow">WORTBAUM · 단어 가지치기 트리</p>
        <button type="button" className="link-btn" onClick={onAgain}>
          ← 처음으로
        </button>
      </div>

      <form
        className="tree-search"
        onSubmit={(e) => {
          e.preventDefault();
          onSearch(word);
        }}
      >
        <input
          value={word}
          onChange={(e) => setWord(e.target.value)}
          placeholder={`다른 단어 (지금: ${data.word})`}
          aria-label="다른 단어 찾기"
          autoComplete="off"
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          maxLength={50}
        />
        <button type="submit" className="btn" disabled={!word.trim()}>
          찾기
        </button>
      </form>

      {multi ? (
        <>
          <p className="tree-input-label">
            입력 단어 · {data.word} <span className="de-tag">Eingabe</span>
          </p>
          <div className="tree-elements" role="tablist" aria-label="단어의 요소 (누르면 그 요소의 가지가 보여요)">
            {data.elements.map((el, i) => (
              <div className="tree-elements-item" key={i}>
                {i > 0 && (
                  <span className="tree-elink" title="요소 사이의 연결요소" aria-label={linkChip(data.links[i - 1]) ? `연결요소 ${data.links[i - 1]}` : "연결요소 없음"}>
                    {linkChip(data.links[i - 1]) ?? "+"}
                  </span>
                )}
                <button type="button" role="tab" className="tree-element" data-i={i % 6} aria-selected={i === active} onClick={() => setActive(i)}>
                  {capitalizeFirst(el.text)}
                </button>
              </div>
            ))}
          </div>
        </>
      ) : null}

      {data.status === "unverified" && (
        <p className="tree-hint">
          분석기는 {data.analyzerParts?.join(" | ")} 로 나눴지만 철자와 맞지 않아서, 쪼개지 않고 <strong>{data.word}</strong> 통째로 찾았어요.
        </p>
      )}
      {nothing && <p className="tree-hint">사전과 말뭉치에서 이 단어가 들어간 합성어를 찾지 못했어요. 철자를 확인하거나 다른 단어를 넣어 보세요.</p>}

      <TreePanel key={`${active}-${element.key}`} element={element} tone={active} />

      <ul className="tree-legend" aria-label="보는 법">
        <li>카드가 클수록 자주 쓰는 말이에요 (말뭉치 빈도)</li>
        <li>흐린 카드는 아주 드문 말이에요</li>
        <li>점선 카드는 사전에는 없고 말뭉치에서만 나온 말이에요</li>
        <li>모서리 숫자는 눌러서 더 뻗을 수 있는 가지 수예요</li>
      </ul>
    </section>
  );
}
