"use client";

import { useCallback, useRef, useState, type ReactNode } from "react";
import type { Decomposition } from "@/lib/schema";
import type { Rank, RankResponse } from "@/lib/tree-schema";
import { relativeFrequency } from "@/lib/tree-view";
import "./freq.css";

/**
 * 블록 맞추기의 독일어 블록을 누르면, 진단한 합성어가 단어 트리(/tree)의 그 조각 가지 목록에서 얼마나 흔한지 보여준다.
 * Kugel 을 누르면 'Kugel- 로 시작하는 합성어' 중 Kugelschreiber 의 순위·빈도, Schreiber 를 누르면 '-schreiber 로 끝나는 합성어' 중의 순위·빈도.
 * 수치는 트리 조회 서비스(포트 8001)의 /rank 에서 처음 누를 때 한 번만 받아 온다.
 */

type Load = { status: "idle" } | { status: "loading" } | { status: "ok"; data: RankResponse } | { status: "error"; message: string };

export interface BlockFreq {
  /** 독일어 형태소 i 를 누를 수 있는가 (합성어의 어근 블록만) */
  canPick: (i: number) => boolean;
  /** 누를 수 없는 독일어 블록에 마우스를 올렸을 때 보여줄 이유(파생어·단일어). 합성어면 null */
  blockedHint: string | null;
  /** 지금 펼친 형태소 번호 */
  selected: number | null;
  pick: (i: number) => void;
  close: () => void;
  load: Load;
}

/** 어근(합성어 요소) 블록의 형태소 번호들. 둘 미만이면 합성어가 아니라서 누를 블록이 없다 */
const rootsOf = (de: Decomposition) => de.morphemes.flatMap((m, i) => (m.role === "root" ? [i] : []));

export function useBlockFreq(de: Decomposition): BlockFreq {
  const [selected, setSelected] = useState<number | null>(null);
  const [load, setLoad] = useState<Load>({ status: "idle" });
  const started = useRef(false);
  const roots = rootsOf(de);
  const word = de.word;

  const fetchOnce = useCallback(async () => {
    if (started.current) return;
    started.current = true;
    setLoad({ status: "loading" });
    try {
      const res = await fetch(`/api/tree/rank?word=${encodeURIComponent(word)}`, { cache: "no-store" });
      const body = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof body?.error === "string" ? body.error : "단어 트리에서 빈도를 가져오지 못했어요.");
      setLoad({ status: "ok", data: body as RankResponse });
    } catch (e) {
      started.current = false; // 다시 누르면 다시 시도한다
      setLoad({ status: "error", message: e instanceof Error ? e.message : "단어 트리 서비스에 연결하지 못했어요." });
    }
  }, [word]);

  return {
    canPick: (i) => roots.length >= 2 && roots.includes(i),
    // 단어 트리는 합성어(단어 + 단어)만 모은 것이라, 어근이 하나뿐인 파생어(Mehr + -heit)는 순위를 낼 수 없다
    blockedHint: roots.length >= 2 ? null : "파생어라서 합성 빈도를 볼 수 없어요. 합성어(단어 + 단어)의 블록만 눌러 볼 수 있어요.",
    selected,
    pick: (i) => {
      setSelected((cur) => (cur === i ? null : i));
      void fetchOnce();
    },
    close: () => setSelected(null),
    load,
  };
}

/** 형태소 번호 → 트리 응답의 요소. 요소 수가 어근 수와 같으면 순서로, 아니면 글자로 맞춘다 */
function elementOf(de: Decomposition, i: number, data: RankResponse) {
  const roots = rootsOf(de);
  const pos = roots.indexOf(i);
  if (pos < 0) return { el: undefined, pos, last: false };
  const el =
    data.elements.length === roots.length
      ? data.elements[pos]
      : data.elements.find((e) => e.text.toLowerCase() === de.morphemes[i].surface.toLowerCase());
  return { el, pos, last: pos === roots.length - 1 };
}

const fmt = (z: number) => z.toFixed(1);

function RankView({ r, word }: { r: Rank; word: string }) {
  const head = r.side === "head";
  const pct = Math.max(1, Math.ceil((r.rank / r.total) * 100));
  const rel = Math.round(relativeFrequency(r.zipf, r.topZipf) * 100);
  const inTop = r.top.some((t) => t.display.toLowerCase() === word.toLowerCase());
  return (
    <div className="freq-rank">
      <p className="freq-line">
        {head ? (
          <>
            <b>{r.piece}-</b> 로 시작하는 합성어
          </>
        ) : (
          <>
            <b>-{r.piece.toLowerCase()}</b> 로 끝나는 합성어
          </>
        )}{" "}
        {r.total}개 중 <strong className="freq-big">{r.rank}위</strong>
        <span className="freq-sub"> · 상위 {pct}%</span>
      </p>
      <p className="freq-line">
        {head ? `${r.piece} 뒤에 -${r.part.toLowerCase()}` : `-${r.piece.toLowerCase()} 앞에 ${r.part}-`}
        {r.link && ` (연결요소 -${r.link}-)`} 가 붙은 <b>{word}</b> 의 빈도 지수 <b>{fmt(r.zipf)}</b>
        {r.zipf <= 0 && <span className="freq-sub"> · 말뭉치에서 찾지 못한 말</span>}
      </p>
      <div className="freq-meter" role="img" aria-label={`이 목록에서 가장 흔한 말 대비 ${rel}%`}>
        <span className="freq-meter-fill" style={{ width: `${rel}%` }} />
      </div>
      <p className="freq-sub">이 목록의 1위 대비 {rel}% · 빈도 지수는 로그 척도라 1 차이가 약 10배예요.</p>
      <ol className="freq-top">
        {r.top.map((t, k) => (
          <li key={t.display} data-me={t.display.toLowerCase() === word.toLowerCase()}>
            <span className="freq-top-n">{k + 1}</span> {t.display} <span className="freq-sub">{fmt(t.zipf)}</span>
          </li>
        ))}
        {!inTop && (
          <li data-me="true">
            <span className="freq-top-n">{r.rank}</span> {word} <span className="freq-sub">{fmt(r.zipf)}</span>
          </li>
        )}
      </ol>
      {!r.exact && <p className="freq-sub">트리에서는 이 조각이 ‘{r.piece}’ 덩어리에 들어 있어서, 그 덩어리의 목록으로 셌어요.</p>}
      {r.source === "corpus" && <p className="freq-sub">사전 밖 말뭉치에서 보충한 합성어라 덜 정확할 수 있어요.</p>}
      <a className="link-btn freq-go" href={`/tree?w=${encodeURIComponent(r.piece)}`}>
        트리에서 {r.piece} 가지 보기 →
      </a>
    </div>
  );
}

/** 누른 블록의 빈도 패널. 블록 맞추기 바로 아래에 둔다 */
export function FreqPanel({ freq, de }: { freq: BlockFreq; de: Decomposition }) {
  const i = freq.selected;
  if (i === null) return null;
  const m = de.morphemes[i];
  const { load } = freq;

  let body: ReactNode;
  if (load.status === "idle" || load.status === "loading") {
    body = (
      <p className="freq-sub" role="status">
        단어 트리에서 찾는 중<span className="dots" aria-hidden="true" />
      </p>
    );
  } else if (load.status === "error") {
    body = <p className="freq-sub" role="alert">{load.message}</p>;
  } else {
    const { el, pos, last } = elementOf(de, i, load.data);
    // 첫 조각은 뒤에 붙는 쪽(head), 끝 조각은 앞에 붙는 쪽(tail), 가운데 조각은 찾은 쪽을 모두
    const sides = pos === 0 ? (["head"] as const) : last ? (["tail"] as const) : (["head", "tail"] as const);
    const shown = el ? sides.map((s) => el[s]).filter((r): r is Rank => !!r) : [];
    body =
      shown.length > 0 ? (
        shown.map((r) => <RankView key={r.side} r={r} word={load.data.word} />)
      ) : (
        <p className="freq-sub">
          {load.data.known
            ? `단어 트리에서 ‘${m.surface}’ 과(와) ${load.data.word} 를 잇는 가지를 찾지 못했어요.`
            : `‘${load.data.word}’ 은(는) 단어 트리 인덱스에 없는 합성어라 빈도를 비교할 수 없어요.`}
        </p>
      );
  }

  return (
    <section className="freq" aria-label={`${m.surface} 조각의 합성 빈도`}>
      <div className="freq-head">
        <p className="board-title">
          합성 빈도 <span className="de-tag">Häufigkeit</span> · {m.surface}
        </p>
        <button type="button" className="link-btn" onClick={freq.close} aria-label="합성 빈도 닫기">
          닫기
        </button>
      </div>
      {body}
    </section>
  );
}
