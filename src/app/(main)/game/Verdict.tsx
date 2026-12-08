"use client";

import type { Verdict, VerdictElement } from "@/lib/verify-schema";
import "./verify.css";

/**
 * 합성어 판정 카드: 입력한 낱말이 정말 합성어인가 — 핵심만 보여 준다.
 *   · 판정 배지(합성어 맞음 / 합성어 아님 / 외래어 / 확인하지 못함)와 한 줄 까닭
 *   · 나눈 요소와 요소마다 실제 단어라는 근거
 *   · 정답과 견준 칸(TP · FP · FN · TN)
 * 판정 규칙의 자세한 설명과 한계는 발표 자료와 verify/결과.md 에 있다. 이전의 긴 설명판은 verify/화면-이전판/ 에 남겨 두었다.
 * 판정 서비스(포트 8003, verify/verify_server.py)가 먼저 고유명사인지, 전철이나 접미사를 떼면 별도의 단어 한 개가 남는 파생어인지를 보고(그렇다면 ‘합성어 아님’),
 * 아니면 나눈 요소가 모두 실제 단어이고 마지막 요소가 명사인지, 글자 통계로만 나눈 분해는 짧은 조각이 우연히 잘린 것은 아닌지를 본다.
 */

export type VerdictLoad = { status: "ok"; data: Verdict } | { status: "off"; message: string };

/** 판정을 받아 온다. 실패해도 던지지 않는다(판정 없이도 화면은 나가야 한다) */
export async function loadVerdict(word: string): Promise<VerdictLoad> {
  try {
    const res = await fetch(`/api/verify?word=${encodeURIComponent(word)}`, { cache: "no-store" });
    const body = await res.json().catch(() => null);
    if (!res.ok) return { status: "off", message: typeof body?.error === "string" ? body.error : "판정을 가져오지 못했어요." };
    return { status: "ok", data: body as Verdict };
  } catch {
    return { status: "off", message: "판정 서비스에 연결하지 못했어요." };
  }
}

/**
 * 화면이 보여 주는 판정 셋.
 *  yes    합성어 맞음: 요소가 모두 실제 단어이고 핵어가 명사이며 낱말 전체 검사도 통과 (verdict ok)
 *  no     합성어 아님: 고유명사(proper), 전철·접미사가 붙은 파생어(prefix · suffix), 나눴지만 요소가 단어가 아니거나 핵어가 명사가 아님(element · head),
 *         나눈 자리가 사전의 음절 경계가 아님(syllable),
 *         낱말 전체 검사에 걸림(short. frequent 는 꺼 둠), 나눌 자리가 없는 낱말(simplex · derived)
 *  loan   외래어: 사전의 어원란이 차용어라고 적음(loan). 합성어인지는 따지지 않고 ‘외래어’라고만 알린다
 *  unsure 확인하지 못함: 나눌 자리도 못 찾고 말뭉치에도 없음(unknown), 분해기의 조각을 철자에 맞추지 못함(unverified),
 *         나눈 조각은 단어로 읽히지만 낱말이 말뭉치에 없고 글자 하나만 다른 낱말이 말뭉치에 있음: 오타로 보임(typo)
 * 평가(행렬 B)는 yes 만 ‘합성어 맞음’으로 세고, no · loan · unsure 는 모두 ‘맞음이 아님’으로 센다.
 */
export type Call = "yes" | "no" | "loan" | "unsure";
export const CALL_LABEL: Record<Call, string> = { yes: "합성어 맞음", no: "합성어 아님", loan: "외래어", unsure: "확인하지 못함" };
export const CALL_OF_REASON: Record<Verdict["reason"], Call> = {
  ok: "yes",
  element: "no",
  head: "no",
  short: "no",
  frequent: "no",
  typo: "unsure",
  loan: "loan",
  syllable: "no",
  proper: "no",
  prefix: "no",
  suffix: "no",
  simplex: "no",
  derived: "no",
  unknown: "unsure",
  unverified: "unsure",
};
/**
 * 화면의 판정. ‘합성어 맞음’이 아닌 낱말 가운데 사전(Wiktionary)의 어원란이 다른 언어에서 왔다고 적은 낱말(wikt.loan)은,
 * 까닭이 무엇이든 ‘합성어 아님’이 아니라 ‘외래어’라고만 알린다. 판정 서버의 결과(verdict · reason)와 평가의 집계는 바뀌지 않는다.
 * 합성어 사전에 통째로 있는 낱말(in_lexicon)과 고유명사 · ‘확인하지 못함’은 그대로 둔다.
 */
export const callOf = (v: Verdict): Call => {
  if (v.verdict === "ok") return "yes";
  const call = CALL_OF_REASON[v.reason];
  return call === "no" && v.wikt?.loan && !v.in_lexicon ? "loan" : call;
};

export type Cell = "TP" | "FP" | "FN" | "TN";

const cellFor = (v: Verdict, compound: boolean): Cell => (v.verdict === "ok" ? (compound ? "TP" : "FP") : compound ? "FN" : "TN");

/**
 * 이 낱말의 정답 (낱말이 정말 합성어인가). 사람이 직접 라벨링한 낱말이면 그 라벨이 먼저이고, 아니면 자동 정답 목록(Wiktionary 표기)이다.
 * 평가 패널의 합친 confusion matrix 와 같은 규칙이다. 어느 쪽에도 없거나 채점 자료가 없으면 null (정답을 모른다).
 */
export function goldOf(v: Verdict | null | undefined): { compound: boolean; source: "human" | "auto" } | null {
  const c = v?.check?.available ? v.check : null;
  if (!c) return null;
  if (c.human) return { compound: c.human.label === "o", source: "human" };
  if (c.item) return { compound: c.item.cls === "compound", source: "auto" };
  return null;
}

/** 이 낱말의 판정을 정답과 견준 칸. 정답을 모르면 null */
export function cellOf(v: Verdict | null | undefined): Cell | null {
  const gold = goldOf(v);
  return v && gold ? cellFor(v, gold.compound) : null;
}

/** 합친 confusion matrix 의 숫자에 들어 있는 낱말인가 (자동 평가의 시험용 · 처음 보는 낱말이거나, 사람이 라벨링한 시험용 낱말) */
export function countedOf(v: Verdict | null | undefined): boolean {
  const c = v?.check?.available ? v.check : null;
  if (!v || !c) return false;
  return c.counted ?? Boolean(c.item && c.item.part === "test" && !v.in_lexicon);
}

export const CELL_RIGHT: Record<Cell, boolean> = { TP: true, TN: true, FP: false, FN: false };
export const CELL_NOTE: Record<Cell, string> = {
  TP: "판정이 맞았어요.",
  FP: "합성어가 아닌 낱말을 ‘합성어 맞음’으로 잘못 통과시켰어요.",
  FN: "실제 합성어를 놓쳤어요.",
  TN: "‘합성어 맞음’으로 통과시키지 않았으니 판정이 맞았어요.",
};

/** 이 낱말의 판정을 정답과 견준 결과: 어느 칸(TP · FP · FN · TN)인지 */
function CheckBlock({ v }: { v: Verdict }) {
  if (!v.check?.available) return null;
  const cell = cellOf(v);
  const gold = goldOf(v);
  return (
    <div className="vf-check">
      <h4 className="vf-h">
        정답과 견줘 보면{" "}
        {cell && (
          <span className="vf-cell" data-right={CELL_RIGHT[cell]}>
            {CELL_RIGHT[cell] ? "✓ 판정이 맞았어요" : "✕ 판정이 틀렸어요"} · {cell}
          </span>
        )}
      </h4>
      <p className="vf-line">
        {cell && gold ? (
          <>
            정답은 ‘{gold.compound ? "합성어" : "합성어 아님"}’({gold.source === "human" ? "사람 라벨" : "자동 정답"})예요. {CELL_NOTE[cell]}
          </>
        ) : (
          "정답 목록에 없는 낱말이라, 판정이 맞았는지는 알 수 없어요."
        )}
      </p>
    </div>
  );
}

/** 배지 글귀. 상태는 색만으로 말하지 않는다: 기호와 글자를 함께 쓴다 */
function badgeOf(v: Verdict): { mark: string; label: string; tone: "ok" | "bad" | "none" | "loan" } {
  const call = callOf(v);
  if (call === "yes") return { mark: "✓", label: CALL_LABEL.yes, tone: "ok" };
  if (call === "no") return { mark: "✕", label: CALL_LABEL.no, tone: "bad" };
  if (call === "loan") return { mark: "↪", label: CALL_LABEL.loan, tone: "loan" };
  return { mark: "–", label: CALL_LABEL.unsure, tone: "none" };
}

/** 형태 분석기(HanTa)의 품사 표지 → 우리말 */
function posLabel(tag: string): string {
  if (tag.startsWith("NN")) return "명사";
  if (tag.startsWith("NE")) return "이름";
  if (tag.startsWith("V")) return "동사";
  if (tag.startsWith("ADJ")) return "형용사";
  if (tag.startsWith("ADV")) return "부사";
  if (tag.startsWith("APP")) return "전치사";
  if (tag.startsWith("ART")) return "관사";
  if (tag.startsWith("CARD")) return "수사";
  if (tag.startsWith("PTK")) return "불변화사";
  if (tag.startsWith("KO")) return "접속사";
  if (tag.startsWith("ITJ")) return "감탄사";
  if (tag.startsWith("P")) return "대명사";
  return tag || "낱말";
}

function evidence(e: VerdictElement): string {
  if (!e.real) return e.z > 0 ? `실제 단어라는 근거를 찾지 못했어요 (말뭉치 빈도 지수 ${e.z.toFixed(1)})` : "실제 단어라는 근거를 찾지 못했어요 (말뭉치에도 없음)";
  const via =
    e.why === "analyzer"
      ? `형태 분석기가 아는 ${posLabel(e.content_tag)}${e.content_form && e.content_form !== e.text.toLowerCase() ? ` (${e.content_form})` : ""}`
      : e.why === "compounds"
        ? `다른 합성어 ${e.prod}개의 구성요소로 사전에 적혀 있어요`
        : e.why === "corpus"
          ? `말뭉치에 실제로 쓰이는 낱말이에요 (빈도 지수 ${e.z.toFixed(1)})`
          : `이름(고유명사)으로 알려져 있어요 (빈도 지수 ${e.z.toFixed(1)})`;
  if (!e.head_ok) return `${via} · 하지만 마지막 요소인데 명사가 아니에요 (${posLabel(e.head_tag)})`;
  if (e.short_weak) return `${via} · 하지만 짧은 조각인데, 다른 합성어의 구성요소로 쓰인 적이 ${e.prod > 0 ? `${e.prod}번뿐이에요` : "없어요"}`;
  return via;
}

/** 합성어 경계를 찾기 전에 먼저 ‘합성어 아님’으로 정한 까닭: 분해기가 낸 분해는 판정에 쓰지 않아서 요소를 보여 주지 않는다 */
const EARLY_NO: Verdict["reason"][] = ["proper", "prefix", "suffix", "loan", "syllable"];

/** 사전의 음절 나눔을 ‘Zin·no·ber’ 꼴로 */
const syllables = (v: Verdict): string => v.wikt?.syll?.[0]?.join("·") ?? "";

/** 글자 하나만 다른 말뭉치 낱말을 입력과 같은 대소문자로 */
function nearForm(v: Verdict): string {
  const form = v.hint?.form ?? "";
  return form && v.word[0] !== v.word[0].toLowerCase() ? form[0].toUpperCase() + form.slice(1) : form;
}

function loanLine(v: Verdict): string {
  const who = v.wikt && v.wikt.head !== v.word ? `‘${v.wikt.head}’` : "이 낱말";
  const how = v.wikt?.loan === "strict" ? "다른 언어에서 빌려 온 말이라고" : "다른 언어에서 들어온 말이라고";
  return `외래어로 보여요. 사전(Wiktionary)에서 ${who}의 어원란이 ${how} 적고 있어요. 통째로 들어온 낱말이라, 합성어인지는 따지지 않았어요.`;
}

function headline(v: Verdict): string {
  if (callOf(v) === "loan") return loanLine(v);
  const bad = v.elements.filter((e) => !e.real).map((e) => `‘${e.text}’`);
  switch (v.reason) {
    case "typo":
      return `나눈 조각은 모두 단어로 읽혀요. 하지만 낱말 자체는 말뭉치에 없고, 글자 하나만 다른 ‘${nearForm(v)}’ 꼴이 말뭉치에 있어요. 철자가 틀렸을 수 있어서 합성어로 확정하지 않았어요.`;
    case "loan":
      return loanLine(v);
    case "syllable":
      return `‘${v.elements.map((e) => e.text).join(" + ")}’로 나누면 조각은 모두 단어로 읽혀요. 하지만 나눈 자리가 사전의 음절 나눔(${syllables(v)})과 맞지 않아요. 합성어는 구성요소의 경계에서 끊어 읽으므로, 이 자리는 합성어의 경계가 아니에요.`;
    case "ok":
      return "합성어로 보여요. 나눈 요소가 모두 실제 독일어 단어이고, 마지막 요소가 명사예요.";
    case "short": {
      const weak = v.elements.filter((e) => e.short_weak).map((e) => `‘${e.text}’`);
      return `나눈 요소가 모두 단어로 읽히기는 해요. 하지만 짧은 조각${weak.length > 0 ? `(${weak.join(", ")})` : ""}이 다른 합성어의 구성요소로 쓰인 적이 없어서, 우연히 단어처럼 잘린 것으로 보고 합성어로 보지 않았어요.`;
    }
    case "frequent":
      return `나눈 요소가 모두 단어로 읽히기는 해요. 하지만 낱말 자체(빈도 지수 ${v.word_zipf.toFixed(2)})가 요소들의 평균(${(v.parts_zipf ?? 0).toFixed(2)}) 이상으로 흔해서, 합성어로 보지 않았어요.`;
    case "proper":
      return "고유명사(이름)로 보여요. 이름은 일단 모두 합성어로 세지 않아요.";
    case "prefix": {
      const d = v.derivation?.find((x) => x.kind !== "suffix");
      return `전철 ‘${d?.affix ?? ""}-’가 붙은 파생어로 보여요. 그 뒤 ‘${d?.base ?? ""}’가 별도의 단어 한 개라서, 단어 둘을 이은 합성어가 아니에요.`;
    }
    case "suffix": {
      const d = v.derivation?.find((x) => x.kind === "suffix");
      return `접미사 ‘-${d?.affix ?? ""}’가 붙은 파생어로 보여요. 그 앞 ‘${d?.base ?? ""}’가 별도의 단어 한 개라서, 단어 둘을 이은 합성어가 아니에요.`;
    }
    case "element":
      return `나눠 보면 ${bad.join(", ")} 요소가 실제 독일어 단어로 확인되지 않아요. 그래서 합성어로 보지 않았어요.`;
    case "head":
      return `마지막 요소 ‘${v.elements[v.elements.length - 1]?.text ?? ""}’가 명사가 아니에요. 독일어 합성명사는 마지막 요소가 명사라서, 합성어로 보지 않았어요.`;
    case "unverified":
      return `분해기가 낸 조각(${v.analyzer.join(" + ")})을 입력한 철자에 맞춰 보지 못해서, 합성어인지 확인하지 못했어요.`;
    case "unknown":
      return "나눌 자리를 찾지 못했고, 낱말도 말뭉치에 없어요. 없는 말이거나, 분해기가 모르는 드문 합성어일 수 있어요.";
    case "derived":
      return "접사가 붙은 파생어로 보여요. 단어 + 단어로 나뉘는 자리가 없어서 합성어가 아니에요.";
    case "simplex":
      return "단어 + 단어로 나눌 자리를 찾지 못했어요. 합성어가 아닌 낱말로 보여요.";
  }
}

function Elements({ items }: { items: VerdictElement[] }) {
  return (
    <ul className="vf-els">
      {items.map((e, i) => {
        const ok = e.real && e.head_ok && !e.short_weak;
        return (
          <li key={i} className="vf-el" data-ok={ok}>
            <span className="vf-el-mark" aria-hidden="true">
              {ok ? "✓" : "✕"}
            </span>
            <span className="vf-el-text">
              {e.text}
              {e.link && <span className="vf-el-link">-{e.link}-</span>}
            </span>
            <span className="vf-el-why">
              <span className="vf-sr">{ok ? "실제 단어: " : "문제: "}</span>
              {evidence(e)}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function VerdictCard({ load }: { load: VerdictLoad }) {
  if (load.status === "off") {
    return (
      <section className="vf-card" aria-label="합성어 판정">
        <div className="vf-head">
          <p className="board-title">
            합성어 판정 <span className="de-tag">Prüfung</span>
          </p>
        </div>
        <p className="vf-sub" role="status">
          {load.message}
        </p>
      </section>
    );
  }
  const v = load.data;
  const badge = badgeOf(v);
  return (
    <section className="vf-card" aria-label="합성어 판정">
      <div className="vf-head">
        <p className="board-title">
          합성어 판정 <span className="de-tag">Prüfung</span>
        </p>
        <span className="vf-badge" data-verdict={badge.tone}>
          <span aria-hidden="true">{badge.mark}</span> {badge.label}
        </span>
      </div>
      <p className="vf-line">{headline(v)}</p>
      {v.elements.length > 0 && !EARLY_NO.includes(v.reason) && callOf(v) !== "loan" && <Elements items={v.elements} />}
      {v.hint && v.reason !== "typo" && (
        <p className="vf-sub">
          ※ 이 낱말은 말뭉치에 없고, 글자 하나만 다른 ‘{nearForm(v)}’ 꼴이 말뭉치에 있어요. 철자를 확인해 보세요.
        </p>
      )}
      {v.resplit && v.first_split && (
        <p className="vf-sub">
          ※ 처음에는 ‘{v.first_split}’로 나눴지만 사전의 음절 나눔({syllables(v)})과 맞지 않아서, 음절 경계에서 다시 나눴어요.
        </p>
      )}
      {v.verdict === "ok" && <p className="vf-sub">※ 사전에 어원이 적혀 있지 않은 외래어는, 우연히 단어 둘로 나뉘면 ‘합성어 맞음’으로 나올 수 있어요.</p>}
      <CheckBlock v={v} />
    </section>
  );
}
