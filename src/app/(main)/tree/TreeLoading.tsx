"use client";

import { useEffect, useState } from "react";

/** 임시 로딩 화면. 기존 Loading.tsx 는 고치지 않고, 같은 모양(클래스)에 트리용 문구만 바꿔서 쓴다. */

const STEPS = [
  { ko: "단어를 나누는 중", de: "Zerlegen" },
  { ko: "붙어 있는 말을 찾는 중", de: "Suchen" },
  { ko: "쓰이는 빈도를 재는 중", de: "Zählen" },
  { ko: "가지를 그리는 중", de: "Zeichnen" },
];

export function TreeLoading({ word }: { word: string }) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 350);
    return () => clearInterval(t);
  }, []);

  return (
    <section className="screen loading" aria-live="polite" aria-busy="true">
      <p className="eyebrow">WURZEL WIRD GESUCHT…</p>

      <div className="specimen" data-size={word.length > 16 ? "xs" : word.length > 11 ? "sm" : "md"}>
        <span className="specimen-label">
          뿌리 <span className="de-tag">Wurzel</span>
        </span>
        <div className="specimen-word" aria-label={word}>
          <span aria-hidden="true">{word}</span>
          <i className="scan" aria-hidden="true" />
        </div>
        <div className="ruler" aria-hidden="true" />
      </div>

      <ol className="steps">
        {STEPS.map((s, i) => {
          const state = i < step ? "done" : i === step ? "active" : "todo";
          return (
            <li key={s.de} className={`step step-${state}`} aria-current={state === "active" ? "step" : undefined}>
              <span className="step-mark" aria-hidden="true">
                {state === "done" ? "✓" : i + 1}
              </span>
              <span className="step-ko">
                {s.ko}
                {state === "active" && <span className="dots" aria-hidden="true" />}
              </span>
              <span className="step-de">{s.de}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
