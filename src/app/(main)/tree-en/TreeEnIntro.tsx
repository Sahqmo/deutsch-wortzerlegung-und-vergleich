"use client";

import type { TreeServiceStatus } from "@/lib/tree-schema";

/** 영어 트리 입력 화면 (독일어 TreeIntro 를 복사해 문구만 바꾼 것) */

const MARQUEE_WORDS = [
  "TRANS + PORT + ATION",
  "IN + SPECT + ION",
  "BIO + LOG + Y",
  "UN + HAPPY + NESS",
  "TRANS + PORT + ATION",
  "IN + SPECT + ION",
  "BIO + LOG + Y",
  "UN + HAPPY + NESS",
];

const STEPS = [
  { n: "1", title: "단어 투입", text: "영어 단어나 조각(spect)을 넣어요" },
  { n: "2", title: "조각 분해", text: "접두사·어근·접미사로 나눠요" },
  { n: "3", title: "가지 뻗기", text: "카드를 눌러 계속 펼쳐요" },
];

export function TreeEnIntro({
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
        <p className="eyebrow">WORD TREE · 말 가지치기</p>
        <h1 id="title">
          <span className="h1-line">영어 단어</span>
          <span className="h1-line pop">가지치기 트리</span>
        </h1>
        <p className="lead">
          단어를 <strong>접두사 · 어근 · 접미사</strong>로 나누고, 그 조각이 앞에 오는 말은 오른쪽으로, 뒤에 오는 말은 왼쪽으로
          <br className="lead-br" /> 가지를 뻗어 보여 드려요. 라틴어·그리스어에서 온 어근(spect, port, log)도 하나의 조각이에요.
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
          <span className="de-tag">Input</span>
        </label>
        <div className="slot-row">
          <input
            id="word"
            value={word}
            onChange={(e) => onWord(e.target.value)}
            placeholder="예: port, transportation, spect"
            autoComplete="off"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            maxLength={40}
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
          예시 단어 <span className="de-tag">Examples</span>
        </p>
        <div className="stage-list">
          {examples.map((ex, i) => (
            <button key={ex} type="button" className="btn btn-stage" onClick={() => onStart(ex)}>
              <span className="stage-no">EXAMPLE {i + 1}</span>
              <span className="stage-word">{ex}</span>
            </button>
          ))}
        </div>
      </div>

      {service && !service.alive && (
        <p className="note-bar">
          영어 단어 트리 서비스가 꺼져 있어요. <code>run.bat</code>으로 실행하면 돼요. (서비스만 켜려면 <code>tree_en\run-tree-en-service.bat</code>)
        </p>
      )}
      {service && service.alive && !service.index && (
        <p className="note-bar">
          서비스는 떠 있는데 영어 트리 인덱스가 아직 없어요. <code>tree_en\build_en_index.py</code>로 먼저 만들어야 해요. (1분 안쪽)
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

      <p className="fineprint">
        분해 자료: MorphoLex-en (Sánchez-Gutiérrez et al., 2018, CC BY-NC-SA 4.0). 어근은 원형으로 맞춰 둔 것이라 철자가 달라도 같은 조각이에요(import = in- + port). 어원 분해라서 지금 뜻과 꼭 맞지는 않아요.
      </p>
    </section>
  );
}
