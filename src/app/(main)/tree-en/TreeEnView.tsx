"use client";

import { useState } from "react";
import type { TreeResponse } from "@/lib/tree-schema";
import { TreeCanvas } from "../tree/TreeCanvas";

/** 영어 트리 화면 (독일어 TreeView 를 복사해 문구만 바꾼 것). 요소 = 입력 단어의 형태소(trans- | port | -ion) */
export function TreeEnView({ data, api, onAgain, onSearch }: { data: TreeResponse; api: string; onAgain: () => void; onSearch: (word: string) => void }) {
  const [active, setActive] = useState(0);
  const [word, setWord] = useState("");
  const element = data.elements[active] ?? data.elements[0];
  const multi = data.elements.length > 1;
  const nothing = data.elements.every((e) => !e.known);

  return (
    <section className="screen tree-view" aria-label={`${data.word}의 가지치기 트리`}>
      <div className="tree-head">
        <p className="eyebrow">WORD TREE · 영어 단어 가지치기 트리</p>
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
            maxLength={40}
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
            입력 단어 · {data.word} <span className="de-tag">Input</span>
          </p>
          <div className="tree-elements" role="tablist" aria-label="단어의 조각 (누르면 그 조각의 가지가 보여요)">
            {data.elements.map((el, i) => (
              <div className="tree-elements-item" key={i}>
                {i > 0 && (
                  <span className="tree-elink" aria-hidden="true">
                    +
                  </span>
                )}
                <button type="button" role="tab" className="tree-element" data-i={i % 6} aria-selected={i === active} onClick={() => setActive(i)}>
                  {el.text}
                </button>
              </div>
            ))}
          </div>
        </>
      ) : null}

      {nothing && <p className="tree-hint">MorphoLex 에서 이 단어(또는 조각)를 찾지 못했어요. 철자를 확인하거나 다른 단어를 넣어 보세요.</p>}

      <TreeCanvas key={`${active}-${element.key}`} element={element} tone={active} api={api} capitalize={false} />

      <ul className="tree-legend" aria-label="보는 법">
        <li>오른쪽 = 이 조각 뒤에 붙어 만든 말, 왼쪽 = 이 조각 앞에 붙어 만든 말</li>
        <li>카드가 클수록 자주 쓰는 말이에요 (말뭉치 빈도)</li>
        <li>a+b 처럼 더하기로 적힌 것은 혼자 쓰이지 않는 중간 어간이에요 (bio+log)</li>
        <li>모서리 숫자는 눌러서 더 뻗을 수 있는 가지 수예요</li>
        <li>카드를 누르면 그 가지만 또렷해지고 나머지는 반투명해져요</li>
        <li>휠로 확대·축소, 휠 클릭(또는 빈 곳) 드래그로 이동</li>
      </ul>
    </section>
  );
}
