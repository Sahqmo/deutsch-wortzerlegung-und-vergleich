"use client";

import { Fragment, useId, useState } from "react";
import { isGuess } from "@/lib/score";
import { DEFAULT_MARGIN } from "@/lib/select";
import type { Decomposition, ScoreBreakdown, TargetResult } from "@/lib/schema";
import { BlockLanes } from "./BlockLanes";
import { gradeOf, LANG_CODE, LANG_LABEL, STATS } from "./grades";
import { useCountUp } from "./useCountUp";

function ScoreRing({ total, delay }: { total: number; delay: number }) {
  const shown = useCountUp(total, 1200, delay);
  const R = 52;
  const C = 2 * Math.PI * R;
  return (
    <div className="ring" role="img" aria-label={`궁합 ${total}퍼센트 (검증되지 않은 탐색 지표)`}>
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle className="ring-bg" cx="60" cy="60" r={R} />
        <circle
          className="ring-fg"
          cx="60"
          cy="60"
          r={R}
          strokeDasharray={C}
          strokeDashoffset={C * (1 - shown / 100)}
          transform="rotate(-90 60 60)"
        />
      </svg>
      <span className="ring-num">
        {shown}
        <small>%</small>
      </span>
      <span className="ring-cap" aria-hidden="true">
        SCHÄTZUNG
      </span>
    </div>
  );
}

function StatBar({
  label,
  hint,
  value,
  delay,
  reference,
}: {
  label: string;
  hint: string;
  value: number;
  delay: number;
  /** 참고 지표: 총점에 들어가지 않는다 */
  reference?: boolean;
}) {
  const shown = useCountUp(Math.round(value), 900, delay);
  const tipId = useId();
  return (
    <div className={`stat${reference ? " stat-ref" : ""}`}>
      {/* 마우스를 올리거나 키보드·터치로 포커스하면 위쪽에 말풍선 설명이 뜬다 */}
      <span className="stat-label" tabIndex={0} aria-describedby={tipId}>
        {label}
        <span className="tip" id={tipId} role="tooltip">
          <strong>{label}</strong>
          {hint}
        </span>
      </span>
      <span className="stat-track">
        <span className="stat-fill" style={{ width: `${shown}%` }} />
      </span>
      <span className="stat-num">{shown}</span>
    </div>
  );
}

export function LangCard({
  de,
  target,
  score,
  rank,
  tied,
  index,
}: {
  de: Decomposition;
  target: TargetResult;
  score: ScoreBreakdown;
  /** 공동 순위(같은 퍼센트면 같은 순위). 대응어를 못 찾았으면 null */
  rank: number | null;
  tied: boolean;
  index: number;
}) {
  const [open, setOpen] = useState(rank === 1);
  const grade = gradeOf(score.total);
  const found = target.found;
  const delay = 250 + index * 150;

  return (
    <article className={`lcard tone-${found ? grade.tone : "gray"}${open ? " is-open" : ""}`} style={{ animationDelay: `${index * 120}ms` }}>
      <button type="button" className="lcard-head" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className={`rank-badge${rank === 1 && found ? " rank-1" : ""}`}>{found && rank ? `${tied ? "공동 " : ""}${rank}위` : "—"}</span>
        <span className="lcard-lang">
          <span className="lang-code">{LANG_CODE[target.lang]}</span>
          <span className="lang-name">{LANG_LABEL[target.lang]}</span>
        </span>
        <span className="lcard-word">{found ? target.decomposition.word : "대응어 없음"}</span>
        <span className="lcard-pct">{found ? `${score.total}%` : "-"}</span>
        <span className="chev" aria-hidden="true">
          {open ? "▴" : "▾"}
        </span>
      </button>

      {open && (
        <div className="lcard-body">
          {!found ? (
            <p className="muted">번역기가 적절한 대응어를 찾지 못했어요.</p>
          ) : (
            <>
              <div className="verdict">
                <ScoreRing total={score.total} delay={delay} />
                <div className="verdict-text">
                  <span className="grade-mark" aria-hidden="true">
                    {grade.mark}
                  </span>
                  <h3 className="grade-title">{grade.title}</h3>
                  <p className="grade-de">{grade.de}</p>
                  <p className="grade-line">{grade.line}</p>
                  {/* 후보 중 점수가 가장 높은 분석을 골랐기 때문에 표시된 점수는 후보 중 최고점이다. 기본 분석 점수를 함께 밝힌다 */}
                  {target.selection && (
                    <p className="conf pick">
                      {target.selection.isDefault
                        ? `◇ 분석 후보 ${target.selection.options.length}개를 비교했고, 기본 분석(${target.selection.label})이 가장 잘 맞았어요.`
                        : `◇ 후보 중 가장 잘 맞는 분석으로 골랐어요: ${target.selection.label} (기본 ${target.selection.defaultLabel} ${target.selection.defaultTotal}% → ${score.total}%)`}
                    </p>
                  )}
                  {target.confidence !== "high" && (
                    <p className="conf">⚠ 자동 추정 · 신뢰도 {target.confidence === "medium" ? "보통" : "낮음"}</p>
                  )}
                </div>
              </div>

              <div className="stats">
                {STATS.map((s, i) => (
                  <Fragment key={s.key}>
                    {!s.inTotal && STATS[i - 1]?.inTotal && <p className="stats-ref-note">참고 · 총점에 넣지 않아요</p>}
                    <StatBar label={s.label} hint={s.hint} value={score[s.key]} delay={delay + 150 + i * 120} reference={!s.inTotal} />
                  </Fragment>
                ))}
              </div>

              <p className="board-title">블록 맞추기 <span className="de-tag">Bausteine</span> · 위: 독일어 / 아래: {LANG_LABEL[target.lang]}</p>
              <BlockLanes de={de} target={target.decomposition} score={score} />

              {(target.comment || score.structureNotes.length > 0 || score.meaningNotes.length > 0) && (
                <p className="bubble">
                  {target.comment}
                  {/* 구조·의미 점수를 조정한 이유는 코멘트 아래 새 줄에 붙인다 */}
                  {[...score.structureNotes, ...score.meaningNotes].map((n, i) => (
                    <span key={i} className="bubble-note">
                      ▽ {n}
                    </span>
                  ))}
                </p>
              )}

              <details className="why">
                <summary>왜 이렇게 나왔어?</summary>
                <ul>
                  {score.groups.map((g, i) => (
                    <li key={i} style={{ ["--lane" as string]: `var(--c${i % 6})` }}>
                      {g.note}
                      {isGuess(g) && <span className="why-tag">의미 점수에서 제외</span>}
                    </li>
                  ))}
                </ul>
                {target.selection && (
                  <>
                    <p className="why-sub">
                      분석 후보별 점수 · 점수가 가장 높은 분석을 고르고, 기본 분석보다 {DEFAULT_MARGIN}점 넘게 높을 때만 바꿔요.
                    </p>
                    <ul>
                      {target.selection.options.map((o, i) => (
                        <li key={i} style={{ ["--lane" as string]: `var(--c${i % 6})` }}>
                          {o.chosen ? "● " : ""}
                          {o.label} · {o.total}%
                          {o.label === target.selection?.defaultLabel ? " (기본 분석)" : ""}
                          {o.excluded ? " (한 덩어리라 선택에서 제외)" : ""}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </details>
            </>
          )}
        </div>
      )}
    </article>
  );
}
