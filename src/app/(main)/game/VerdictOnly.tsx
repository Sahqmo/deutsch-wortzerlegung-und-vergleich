"use client";

import { EvalPanel } from "./EvalPanel";
import { TranslationCard } from "./TranslationCard";
import { VerdictCard, type VerdictLoad } from "./Verdict";

/**
 * 판정과 번역만 보여 주는 결과 화면. 분해 비교·점수 진단은 ‘합성어 맞음’으로 판정됐을 때만 하므로,
 * 그렇지 않은 입력(합성어 아님 · 외래어 · 확인하지 못함)과 판정 서비스에 닿지 못한 경우에는 이 화면이 나온다.
 * 그런 낱말에도 영어·한국어 번역은 보여 준다(translate). 점검용 링크(check=1)는 판정만 보여 주려고 번역을 끈다.
 * 합성어 맞음이었는데 분해 비교·점수 진단이 막힌 경우(failed)에도 판정은 그대로 보여 준다.
 */
export function VerdictOnly({
  word,
  verdict,
  note,
  failed,
  translate,
  onAgain,
}: {
  word: string;
  verdict: VerdictLoad;
  note: string;
  failed: boolean;
  translate: boolean;
  onAgain: () => void;
}) {
  return (
    <section className="screen result" aria-labelledby="result-title">
      <p className="eyebrow">PRÜFUNG · 판정 결과</p>
      <h2 id="result-title" className="word-title">
        {word}
      </h2>

      <VerdictCard load={verdict} />

      {translate && <TranslationCard word={word} />}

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
