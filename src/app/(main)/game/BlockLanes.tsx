import { isGuess } from "@/lib/score";
import type { Decomposition, Morpheme, ScoreBreakdown } from "@/lib/schema";
import type { BlockFreq } from "./BlockFreq";
import { RELATION } from "./grades";

const ORIGIN_LABEL = { native: "토박이", sino: "한자어", loan: "외래어", calque: "번역차용", unknown: "불명" } as const;

function Block({ m, pressed, onPick, hint }: { m: Morpheme; pressed?: boolean; onPick?: () => void; hint?: string }) {
  const affix = m.role !== "root";
  const inner = (
    <>
      <span className="blk-main">{m.surface}</span>
      {m.lemma !== m.surface && <span className="blk-sub">{m.lemma}</span>}
      {m.gloss && <span className="blk-gloss">{m.gloss}</span>}
      {m.origin === "loan" && <span className="blk-tag">{ORIGIN_LABEL.loan}</span>}
      {m.origin === "sino" && <span className="blk-tag blk-tag-soft">{ORIGIN_LABEL.sino}</span>}
    </>
  );
  // 합성어의 독일어 요소 블록은 눌러서 단어 트리의 합성 빈도를 볼 수 있다 (BlockFreq)
  if (onPick) {
    return (
      <button type="button" className={`blk blk-pick${affix ? " blk-affix" : ""}`} aria-pressed={Boolean(pressed)} title="눌러서 합성 빈도 보기" onClick={onPick}>
        {inner}
      </button>
    );
  }
  // hint: 누를 수 없는 이유(파생어 등). 마우스를 올리면 작은 말풍선(title)으로 보인다
  return (
    <span className={`blk${affix ? " blk-affix" : ""}`} title={hint}>
      {inner}
    </span>
  );
}

/** 정렬 그룹마다 한 줄기(lane): 위에 독일어 블록, 아래에 대응어 블록, 가운데에 관계 스티커. */
export function BlockLanes({ de, target, score, freq }: { de: Decomposition; target: Decomposition; score: ScoreBreakdown; freq?: BlockFreq }) {
  return (
    <div className="lanes" role="list" aria-label="요소 짝 맞추기">
      {score.groups.map((g, i) => {
        const rel = RELATION[g.relation];
        // 번역 근거 없이 자리로만 짝지은 추정은 '비슷' 이 아니라 '추정' 으로 보여준다 (의미 점수에 들어가지 않음)
        const guess = isGuess(g);
        const label = guess ? "자리로 추정" : rel.label;
        const top = g.de.flatMap((idx) => (de.morphemes[idx] ? [{ idx, m: de.morphemes[idx] }] : []));
        const bottom = g.target.map((idx) => target.morphemes[idx]).filter(Boolean);
        return (
          <div
            key={i}
            role="listitem"
            className={`lane lane-${g.relation}${guess ? " lane-guess" : ""}`}
            style={{ ["--lane" as string]: `var(--c${i % 6})`, animationDelay: `${i * 90}ms` }}
          >
            <div className="lane-row">
              {top.length ? (
                top.map(({ idx, m }) =>
                  freq?.canPick(idx) ? (
                    <Block key={idx} m={m} pressed={freq.selected === idx} onPick={() => freq.pick(idx)} />
                  ) : (
                    <Block key={idx} m={m} hint={freq?.blockedHint ?? undefined} />
                  ),
                )
              ) : (
                <span className="blk blk-empty">독일어엔 없음</span>
              )}
            </div>
            <div className="lane-link" title={g.note}>
              <span className="lane-line" aria-hidden="true" />
              <span className="sticker" aria-label={label}>
                {rel.sign} {label}
              </span>
              <span className="lane-line" aria-hidden="true" />
            </div>
            <div className="lane-row">
              {bottom.length ? bottom.map((m, k) => <Block key={k} m={m} />) : <span className="blk blk-empty">대응 없음</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}
