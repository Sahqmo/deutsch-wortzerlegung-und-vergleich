"use client";

import type { TreeServiceStatus } from "@/lib/tree-schema";

// 전광판에 흐르는 합성어 예시 (한 묶음을 두 번 반복해 폭을 충분히 채운다)
const MARQUEE_WORDS = [
  "REGEN + SCHIRM + STÄNDER",
  "STARK + REGEN + BOGEN",
  "KRANKEN + HAUS",
  "SONNEN + SCHIRM",
  "REGEN + SCHIRM + STÄNDER",
  "STARK + REGEN + BOGEN",
  "KRANKEN + HAUS",
  "SONNEN + SCHIRM",
];

const STEPS = [
  { n: "1", title: "단어 투입", text: "독일어 명사를 넣어요" },
  { n: "2", title: "요소 분해", text: "합성어는 경계에서 나눠요" },
  { n: "3", title: "가지 뻗기", text: "카드를 눌러 계속 펼쳐요" },
];

export function TreeIntro({
  word,
  onWord,
  onStart,
  examples,
  service,
  error,
}: {
  word: string;
  onWord: (w: string) => void;
  onStart: (w: string) => void;
  examples: string[];
  /** null 이면 아직 모른다(확인 중) */
  service: TreeServiceStatus | null;
  error: string | null;
}) {
  return (
    <section className="screen intro" aria-labelledby="title">
      <div className="marquee" aria-hidden="true">
        <div className="marquee-track">
          {[0, 1].map((copy) => (
            <div className="marquee-group" key={copy}>
              {MARQUEE_WORDS.map((w, i) => (
                <span key={i}>{w}</span>
              ))}
            </div>
          ))}
        </div>
      </div>

      <div className="hero">
        <p className="eyebrow">WORTBAUM · 말 가지치기</p>
        <h1 id="title">
          <span className="h1-line">독일어 단어</span>
          <span className="h1-line pop">가지치기 트리</span>
        </h1>
        <p className="lead">
          단어 하나를 넣으면, 그 단어가 <strong>앞에 오는 말은 오른쪽으로, 뒤에 오는 말은 왼쪽으로</strong>
          <br className="lead-br" /> 가지를 뻗어 보여 드려요. 자주 쓰는 말일수록 카드가 커요.
        </p>
      </div>

      <form
        className="slot"
        onSubmit={(e) => {
          e.preventDefault();
          onStart(word);
        }}
      >
        <label htmlFor="word" className="slot-label">
          <span className="slot-dot" aria-hidden="true" /> 단어 투입구
          <span className="de-tag">Eingabe</span>
        </label>
        <div className="slot-row">
          <input
            id="word"
            value={word}
            onChange={(e) => onWord(e.target.value)}
            placeholder="예: Regen, Regenschirm"
            autoComplete="off"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            maxLength={50}
          />
          <button type="submit" className="btn btn-primary" disabled={!word.trim()}>
            가지 뻗기 <span aria-hidden="true">→</span>
          </button>
        </div>
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
      </form>

      <div className="stage-pick">
        <p className="mini-title">
          예시 단어 <span className="de-tag">Beispiele</span>
        </p>
        <div className="stage-list">
          {examples.map((ex, i) => (
            <button key={ex} type="button" className="btn btn-stage" onClick={() => onStart(ex)}>
              <span className="stage-no">BEISPIEL {i + 1}</span>
              <span className="stage-word">{ex}</span>
            </button>
          ))}
        </div>
      </div>

      {service && !service.alive && (
        <p className="note-bar">
          단어 트리 서비스가 꺼져 있어요. <code>run-tree.bat</code>으로 실행하면 돼요. (서비스만 켜려면 <code>tree\run-tree-service.bat</code>)
        </p>
      )}
      {service && service.alive && !service.index && (
        <p className="note-bar">
          서비스는 떠 있는데 트리 인덱스가 아직 없어요. <code>tree\build_index.py</code>로 먼저 만들어야 해요. (처음 한 번, 약 18분)
        </p>
      )}

      <ol className="how">
        {STEPS.map((s) => (
          <li key={s.n}>
            <span className="how-n">{s.n}</span>
            <strong>{s.title}</strong>
            <span>{s.text}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
