"use client";

import { useRef, useState, type CSSProperties } from "react";
import type { EvalSummary, Manual, Verdict } from "@/lib/verify-schema";
import { CALL_LABEL, CELL_NOTE, CELL_RIGHT, callOf, cellOf, countedOf, goldOf, type Cell } from "./Verdict";
import "./verify.css";

/**
 * 판정 평가 결과 패널 — 핵심만 보여 준다.
 *   · 입력한 낱말이 confusion matrix 의 어느 칸(TP · FP · FN · TN)인지
 *   · 합친 confusion matrix (자동 정답 + 사람이 라벨링한 낱말) 와 재현율 · 특이도 · 정밀도(95% 구간)
 *   · 칸별 낱말 (눌러서 다시 점검)
 *   · 참고: 사람이 라벨링한 표본만으로 잰 결과
 * 자세한 설명(판정 규칙, 정답 데이터, 한계)은 verify/README.md 에 있다. 평가 스크립트와 긴 결과 문서는 커밋 fa22087 에 있다.
 * 수치는 verify/results/manual_eval.json 과 summary.json 이고, 펼칠 때 한 번만 받는다.
 */

type Load = { status: "idle" } | { status: "loading" } | { status: "ok"; data: EvalSummary } | { status: "error"; message: string };
type Stat = { value: number | null; lo: number | null; hi: number | null };
type Counts = { tp: number; fp: number; fn: number; tn: number };
type PooledList = NonNullable<NonNullable<Manual["pooled"]>["words"]>["fp"];

const INFO = { goldPos: "정답: 합성어", goldNeg: "정답: 합성어 아님 · 없는 말", predPos: "판정: 합성어 맞음", predNeg: "판정: 합성어 아님 · 외래어 · 확인 못함" };
const SAMPLE_INFO = { goldPos: "사람: 합성어 (o)", goldNeg: "사람: 합성어 아님 (x)", predPos: INFO.predPos, predNeg: INFO.predNeg };
/** 놓친 합성어의 까닭 (칸별 낱말 목록의 낱말 옆에 적는다) */
const MISS_NOTE: Record<string, string> = {
  unknown: "나눌 자리를 못 찾음 · 말뭉치에 없음",
  simplex: "나눌 자리를 못 찾음",
  derived: "파생어로 봄",
  unverified: "조각을 철자에 맞추지 못함",
  proper: "고유명사로 봄",
  prefix: "전철이 붙은 파생어로 봄",
  suffix: "접미사가 붙은 파생어로 봄",
  element: "요소가 단어로 확인되지 않음",
  head: "마지막 요소를 명사로 못 봄",
  short: "짧은 조각이 다른 합성어에 쓰인 적이 거의 없음",
  frequent: "낱말이 요소들보다 더 흔함",
  typo: "오타로 봄 (글자 하나만 다른 낱말이 말뭉치에 있음)",
  loan: "외래어로 봄 (사전의 어원란이 차용어라고 적음)",
  syllable: "나눈 자리가 사전의 음절 경계가 아님",
};
const SRC_NAME = { human: "사람 라벨", auto: "자동 정답", pseudo: "평가용으로 만든 없는 말" } as const;

const count = (n: number) => n.toLocaleString("ko-KR");
const ratio = (v: number | null) => (v === null ? "–" : `${(v * 100).toFixed(1)}%`);
const range = (s: Stat) => (s.lo === null || s.hi === null ? "" : `95% 구간 ${(s.lo * 100).toFixed(1)} ~ ${(s.hi * 100).toFixed(1)}%`);

function Matrix({ m, info, label, mark }: { m: Counts; info: typeof INFO; label: string; mark?: Cell }) {
  const rows = [
    { gold: info.goldPos, total: m.tp + m.fn, cells: [{ tag: "TP", right: true, n: m.tp }, { tag: "FN", right: false, n: m.fn }] },
    { gold: info.goldNeg, total: m.fp + m.tn, cells: [{ tag: "FP", right: false, n: m.fp }, { tag: "TN", right: true, n: m.tn }] },
  ];
  return (
    <table className="vf-cm">
      <caption className="vf-sr">{label} confusion matrix. 줄은 정답, 칸은 판정.</caption>
      <thead>
        <tr>
          <th scope="col">정답 ＼ 판정</th>
          <th scope="col">{info.predPos}</th>
          <th scope="col">{info.predNeg}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.gold}>
            <th scope="row">
              {row.gold}
              <br />
              {count(row.total)}건
            </th>
            {row.cells.map((c) => {
              const share = row.total ? c.n / row.total : 0;
              return (
                // 칸의 진하기 = 이 줄(정답)에서 차지하는 비율. 최대 60% 까지만 섞어 글자 대비를 지킨다
                <td key={c.tag} data-mine={mark === c.tag ? "true" : undefined} style={{ ["--vf-mix"]: `${Math.round(share * 60)}%` } as CSSProperties} title={`${c.tag}: ${count(c.n)}건 (이 줄의 ${(share * 100).toFixed(1)}%)`}>
                  {mark === c.tag && <span className="vf-cm-here">▶ 입력한 낱말은 여기</span>}
                  <span className="vf-cm-tag">
                    {c.right ? "✓ 맞음" : "✕ 틀림"} · {c.tag}
                  </span>
                  <span className="vf-cm-n">{count(c.n)}</span>
                  <span className="vf-cm-share">이 줄의 {(share * 100).toFixed(1)}%</span>
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Tiles({ recall, specificity, precision }: { recall: Stat; specificity: Stat; precision: Stat }) {
  return (
    <div className="vf-tiles">
      {[
        { label: "재현율", s: recall, note: "실제 합성어 중 ‘합성어 맞음’을 받은 비율" },
        { label: "특이도", s: specificity, note: "합성어가 아닌 낱말·없는 말 중 걸러 낸 비율" },
        { label: "정밀도", s: precision, note: "‘합성어 맞음’이라 한 낱말 중 실제 합성어인 비율" },
      ].map((x) => (
        <div key={x.label} className="vf-tile" title={x.note}>
          <span className="vf-tile-label">{x.label}</span>
          <span className="vf-tile-value">{ratio(x.s.value)}</span>
          <span className="vf-tile-note">{range(x.s)}</span>
        </div>
      ))}
    </div>
  );
}

/** 한 칸에 든 낱말들. 낱말을 누르면 새 탭에서 그 낱말의 판정만 연다 (/?w=낱말&check=1: 번역·점수 진단은 건너뛴다). 점선 테두리 = 사람이 라벨링한 낱말 */
function WordList({ title, list, detail }: { title: string; list: PooledList; detail?: "split" | "reason" }) {
  const all = list.items.length === list.total;
  return (
    <details className="vf-words">
      <summary>
        {title} · {all ? `${count(list.total)}개 전부` : `${count(list.total)}개 중 무작위 ${count(list.items.length)}개`}
      </summary>
      <div className="vf-words-body">
        <ul className="vf-word-list">
          {list.items.map((w) => {
            const more = detail === "split" ? w.split : detail === "reason" ? (MISS_NOTE[w.reason] ?? w.reason) : "";
            return (
              <li key={w.word}>
                <a href={`/?w=${encodeURIComponent(w.word)}&check=1`} target="_blank" rel="noopener" data-src={w.src} title={`정답: ${SRC_NAME[w.src]} · 새 탭에서 판정 보기`}>
                  {w.word}
                  {more && <span className="vf-flag">{detail === "split" ? `→ ${more}` : more}</span>}
                  {w.src === "pseudo" && <span className="vf-flag">(없는 말)</span>}
                </a>
              </li>
            );
          })}
        </ul>
      </div>
    </details>
  );
}

function Body({ data, verdict }: { data: EvalSummary; verdict?: Verdict | null }) {
  const pooled = data.manual?.pooled;
  const sample = data.manual?.test;
  // 합친 결과가 없으면(manual_eval.json 이 없을 때) 자동 정답으로 잰 주 행렬(B · 처음 보는 낱말)을 보여 준다
  const auto = data.matrices.find((x) => x.id === "B" && x.subset === "unseen" && x.cond === "on") ?? data.matrices[0];
  const autoStat = (key: "precision" | "recall" | "specificity"): Stat => ({ value: auto.metrics[key], lo: auto.ci?.[key]?.[0] ?? null, hi: auto.ci?.[key]?.[1] ?? null });
  const view = pooled
    ? { counts: pooled as Counts, recall: pooled.recall, specificity: pooled.specificity, precision: pooled.precision, lead: `자동 정답(처음 보는 낱말 ${count(pooled.n_auto)}개)에 사람이 직접 라벨링한 낱말을 합친 ${count(pooled.n)}개로 쟀어요.` }
    : { counts: auto as Counts, recall: autoStat("recall"), specificity: autoStat("specificity"), precision: autoStat("precision"), lead: `자동 정답으로 처음 보는 낱말 ${count(auto.n)}개를 쟀어요.` };

  // 입력한 낱말이 이 표의 어느 칸인가 (정답: 사람 라벨이 먼저, 없으면 자동 정답)
  const cell = cellOf(verdict);
  const gold = goldOf(verdict);
  const counted = countedOf(verdict);
  const pseudoNote = pooled ? `특이도에는 만든 없는 말 ${count(pooled.n_pseudo)}개가 들어 있어요(빼면 ${ratio(pooled.specificity_real.value)}). 사람 라벨은 전체의 ${((100 * (pooled.n_overridden + pooled.n_extra)) / pooled.n).toFixed(1)}%예요.` : "";

  return (
    <div className="vf-eval-body">
      <section aria-label="합친 결과">
        <p className="vf-lead">{view.lead}</p>
        {verdict && (
          <p className="vf-line">
            {cell && gold ? (
              <>
                <b>
                  ‘{verdict.word}’은(는) {cell} 칸이에요.
                </b>{" "}
                정답 ‘{gold.compound ? "합성어" : "합성어 아님"}’({SRC_NAME[gold.source]}) · 판정 ‘{CALL_LABEL[callOf(verdict)]}’. {CELL_NOTE[cell]}
                {!counted && " (표의 숫자에는 들어 있지 않은 낱말이에요.)"}
              </>
            ) : (
              <>
                <b>‘{verdict.word}’은(는) 정답을 몰라서 어느 칸인지 알 수 없어요.</b>
              </>
            )}
          </p>
        )}
        <Matrix m={view.counts} info={INFO} label="합친 목록" mark={cell ?? undefined} />
        <Tiles recall={view.recall} specificity={view.specificity} precision={view.precision} />
        {pseudoNote && <p className="vf-sub">{pseudoNote}</p>}
      </section>

      {pooled?.words && (
        <section aria-label="칸별 낱말">
          <p className="vf-sub">칸별 낱말 · 눌러서 새 탭에서 판정을 다시 볼 수 있어요. 점선 테두리는 사람이 라벨링한 낱말이에요.</p>
          <WordList title="✕ FP · 합성어가 아닌데 ‘합성어 맞음’" list={pooled.words.fp} detail="split" />
          <WordList title="✕ FN · 합성어인데 판정이 ‘합성어 아님’·‘외래어’로 막음" list={pooled.words.fn_blocked} detail="reason" />
          <WordList title="✕ FN · 합성어인데 나눌 자리를 못 찾음" list={pooled.words.fn_nosplit} detail="reason" />
          <WordList title="✓ TP · 합성어를 ‘합성어 맞음’으로" list={pooled.words.tp} detail="split" />
          <WordList title="✓ TN · 합성어가 아닌 낱말을 걸러 냄 (없는 말 제외)" list={pooled.words.tn} />
        </section>
      )}

      {sample && (
        <details className="vf-aux">
          <summary>참고 · 사람이 라벨링한 무작위 표본만으로 잰 결과 ({count(sample.n)}개)</summary>
          <div className="vf-eval-body">
            <Matrix m={sample} info={SAMPLE_INFO} label="사람이 라벨링한 시험용 낱말" mark={verdict?.check?.human?.from === "test" ? (cellOf(verdict) ?? undefined) : undefined} />
            <Tiles recall={sample.recall} specificity={sample.specificity} precision={sample.precision} />
            <p className="vf-sub">정밀도는 표본의 합성어 비율({ratio((sample.tp + sample.fn) / sample.n)})을 일부러 높게 맞춘 값이라 실제 입력의 정밀도가 아니에요.</p>
          </div>
        </details>
      )}
    </div>
  );
}

export function EvalPanel({ verdict }: { verdict?: Verdict | null }) {
  const [load, setLoad] = useState<Load>({ status: "idle" });
  const started = useRef(false);

  async function fetchOnce() {
    if (started.current) return;
    started.current = true;
    setLoad({ status: "loading" });
    try {
      const res = await fetch("/api/verify/summary", { cache: "no-store" });
      const body = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof body?.error === "string" ? body.error : "평가 결과를 가져오지 못했어요.");
      setLoad({ status: "ok", data: body as EvalSummary });
    } catch (e) {
      started.current = false; // 다시 펼치면 다시 시도한다
      setLoad({ status: "error", message: e instanceof Error ? e.message : "평가 결과를 가져오지 못했어요." });
    }
  }

  const cell = cellOf(verdict); // 입력한 낱말의 칸: 접혀 있어도 보이게 제목 줄에 적는다

  return (
    <>
      <details className="vf-eval" onToggle={(e) => e.currentTarget.open && void fetchOnce()}>
        <summary>
          판정 평가 결과 <span className="de-tag">Auswertung</span> · 이 판정은 얼마나 맞을까? (confusion matrix)
          {cell && (
            <span className="vf-cell" data-right={CELL_RIGHT[cell]}>
              입력한 낱말: {CELL_RIGHT[cell] ? "✓" : "✕"} {cell}
            </span>
          )}
        </summary>
        {load.status === "ok" ? (
          <Body data={load.data} verdict={verdict} />
        ) : (
          <div className="vf-eval-body">
            <p className="vf-sub" role={load.status === "error" ? "alert" : "status"}>
              {load.status === "error" ? load.message : "평가 결과를 불러오는 중이에요…"}
            </p>
          </div>
        )}
      </details>
      <p className="vf-credit">
        합성어 사전과 평가 정답은 Wiktionary(CC BY-SA 4.0) 등을 바탕으로 만들었어요. 자세한 출처는 저장소 README 의 ‘자료와 출처’에 있어요.
      </p>
    </>
  );
}
