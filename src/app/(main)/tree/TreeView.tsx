"use client";

import { useState } from "react";
import type { TreeResponse } from "@/lib/tree-schema";
import { capitalizeFirst, linkChip } from "@/lib/tree-view";
import { TreeCanvas } from "./TreeCanvas";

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
        <button type="button" className="link-btn" onClick={onAgain}>
          ← 처음으로
        </button>
      </div>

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

      {/* 요소를 바꾸면 캔버스를 새로 만든다(펼친 가지·카메라가 요소마다 따로) */}
      <TreeCanvas key={`${active}-${element.key}`} element={element} tone={active} />

      <ul className="tree-legend" aria-label="보는 법">
        <li>카드가 클수록 자주 쓰는 말이에요 (말뭉치 빈도)</li>
        <li>흐린 카드는 아주 드문 말이에요</li>
        <li>점선 카드는 사전에는 없고 말뭉치에서만 나온 말이에요</li>
        <li>모서리 숫자는 눌러서 더 뻗을 수 있는 가지 수예요</li>
        <li>카드를 누르면 그 가지만 또렷해지고 나머지는 반투명해져요 (빈 곳을 누르면 풀려요)</li>
        <li>휠로 확대·축소, 휠 클릭(또는 빈 곳) 드래그로 이동</li>
      </ul>
    </section>
  );
}
