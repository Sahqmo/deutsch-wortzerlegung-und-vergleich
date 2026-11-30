"use client";

import { Fragment, useState } from "react";
import type { AnalyzeResponse } from "@/lib/schema";
import { useBlockFreq } from "./BlockFreq";
import { LANG_LABEL, LANG_SHORT } from "./grades";
import { LangCard } from "./LangCard";

export function Result({ data, onAgain }: { data: AnalyzeResponse; onAgain: () => void }) {
  const { analysis, scores, source } = data;
  // 순위는 없다. 언어는 서비스가 준 순서(영어, 한국어) 그대로 보여 준다.
  const cards = analysis.targets.flatMap((t) => {
    const score = scores.find((s) => s.lang === t.lang);
    return score ? [{ target: t, score }] : [];
  });
  const found = cards.filter((c) => c.target.found);
  const [copied, setCopied] = useState(false);
  // 언어별 칸을 따로 두지 않고 한 칸에 하나씩 보여 준다. 칸 왼쪽 위 [영/한] 으로 바꾼다.
  const [picked, setPicked] = useState(0);
  const current = cards[Math.min(picked, cards.length - 1)];
  const freq = useBlockFreq(analysis.de);

  async function copy() {
    const lines = [
      `독일어 합성어 상성 진단소 · 재미용 탐색 지표`,
      `「${analysis.de.word}」 (${analysis.de.morphemes.map((m) => m.lemma).join(" + ")})`,
      ...found.map((c) => `${LANG_LABEL[c.target.lang]} ${c.target.decomposition.word} (짜임 점수 ${c.score.total}%, 참고용)`),
      `${location.origin}/?w=${encodeURIComponent(analysis.de.word)}`,
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("복사해서 공유하세요", lines.join("\n"));
    }
  }

  return (
    <section className="screen result" aria-labelledby="result-title">
      <p className="eyebrow">ERGEBNIS · 진단 완료</p>
      <h2 id="result-title" className="word-title">
        {analysis.de.word}
      </h2>

      <div className="split" aria-label="독일어 분해 결과">
        {analysis.de.morphemes.map((m, i) => (
          <span key={i} className={`piece${m.role !== "root" ? " piece-affix" : ""}`} style={{ animationDelay: `${i * 110}ms`, ["--hue" as string]: (i * 61 + 20) % 360 }}>
            <span className="piece-main">{m.lemma}</span>
            {m.gloss && <span className="piece-gloss">{m.gloss}</span>}
          </span>
        ))}
        {analysis.de.linking.length > 0 && (
          <span className="piece piece-link" title="합성할 때 끼는 연결요소">
            <span className="piece-main">-{analysis.de.linking.join("/")}-</span>
            <span className="piece-gloss">연결요소</span>
          </span>
        )}
      </div>

      {found.length > 0 ? (
        <p className="muted">독일어 요소와 대응어의 요소를 블록으로 맞춰 봤어요. 칸 왼쪽 위 [영/한] 으로 언어를 바꿔 볼 수 있고, 점수는 참고용이라 맨 아래에 접어 두었어요.</p>
      ) : (
        <p className="alert">두 언어 모두 적절한 대응어를 찾지 못했어요.</p>
      )}

      {current && (
        <div className="cards">
          <LangCard
            de={analysis.de}
            target={current.target}
            score={current.score}
            index={0}
            freq={freq}
            switcher={
              cards.length > 1 && (
                <div className="lang-switch" role="group" aria-label="보여 줄 언어 고르기">
                  <span className="lang-switch-mark" aria-hidden="true">
                    [
                  </span>
                  {cards.map((c, i) => (
                    <Fragment key={c.target.lang}>
                      {i > 0 && (
                        <span className="lang-switch-mark" aria-hidden="true">
                          /
                        </span>
                      )}
                      <button
                        type="button"
                        className="lang-switch-btn"
                        aria-pressed={c === current}
                        aria-label={LANG_LABEL[c.target.lang]}
                        onClick={() => setPicked(i)}
                      >
                        {LANG_SHORT[c.target.lang]}
                      </button>
                    </Fragment>
                  ))}
                  <span className="lang-switch-mark" aria-hidden="true">
                    ]
                  </span>
                </div>
              )
            }
          />
        </div>
      )}

      <div className="actions">
        <button type="button" className="btn btn-primary" onClick={onAgain}>
          ↺ 다른 단어로 다시
        </button>
        <button type="button" className="btn btn-ghost" onClick={copy}>
          {copied ? "✔ 복사됨!" : "결과 복사"}
        </button>
      </div>

      <p className="fineprint">
        <span className="de-tag">Hinweis</span>{" "}
        {source === "demo" ? "미리 준비된 예시 결과예요. " : ""}
        번역기와 사전 라이브러리로 자동 분석한 재미용 추정치예요. 분해와 대응어는 틀릴 수 있고, 점수는 아직 검증하지 않은 탐색 지표예요. 점수는 구조 50점(짜임 종류 · 요소 대응 · 핵심어 자리 · 접사 평행 · 순서)과 의미 50점(핵심어 뜻 · 수식어 뜻)을 더한 값이에요(배점도 정해 둔 값이고, 해당 없는 항목의 배점은 같은 쪽 다른 항목에 나눠 줘요). 번역 근거 없이 자리만 보고 짝지은 요소는 의미 점수에 넣지 않았고, 통째로 합쳐진 짝은 요소끼리 뜻을 나눠 셌고, 토박이력은 참고용이라 총점에 넣지 않았어요. 한자어는 쪼개는 방법이 여럿이라, 후보 중 점수가 가장 높은 분석을 골라 보여줘요.
      </p>
    </section>
  );
}
