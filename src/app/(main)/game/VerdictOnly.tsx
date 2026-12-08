"use client";

import { EvalPanel } from "./EvalPanel";
import { VerdictCard, type VerdictLoad } from "./Verdict";

/**
 * 판정만 보여 주는 결과 화면. 번역·점수 진단은 ‘합성어 맞음’으로 판정됐을 때만 하므로,
 * 그렇지 않은 입력(합성어 아님 · 확인하지 못함)과 판정 서비스에 닿지 못한 경우에는 이 화면이 나온다.
 * 합성어 맞음이었는데 번역·점수 진단이 막힌 경우(failed)에도 판정은 그대로 보여 준다.
 */
export function VerdictOnly({ word, verdict, note, failed, onAgain }: { word: string; verdict: VerdictLoad; note: string; failed: boolean; onAgain: () => void }) {
  return (
    <section className="screen result" aria-labelledby="result-title">
      <p className="eyebrow">PRÜFUNG · 판정 결과</p>
      <h2 id="result-title" className="word-title">
        {word}
      </h2>

      <VerdictCard load={verdict} />

      <p className={failed ? "alert" : "muted"} role={failed ? "alert" : "status"}>
        {note}
      </p>

      <EvalPanel verdict={verdict.status === "ok" ? verdict.data : null} />

      <div className="actions">
        <button type="button" className="btn btn-primary" onClick={onAgain}>
          ↺ 다른 단어로 다시
        </button>
      </div>
    </section>
  );
}
