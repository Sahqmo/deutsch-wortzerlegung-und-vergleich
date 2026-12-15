"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AnalyzeResponse } from "@/lib/schema";
import { Intro } from "./game/Intro";
import { Loading } from "./game/Loading";
import { Result } from "./game/Result";
import { callOf, loadVerdict, type VerdictLoad } from "./game/Verdict";
import { VerdictOnly } from "./game/VerdictOnly";
import { clearCollection, loadCollection, saveEntry, type Entry } from "./game/history";
import { LANG_CODE } from "./game/grades";

const EXAMPLES = ["Kugelschreiber", "Abfahrtszeit", "Krankenhaus", "Handschuh"];
const MIN_LOADING_MS = 1800; // 번역·점수 진단을 기다리는 동안 로딩 연출이 보일 최소 시간
const WORD_RE = /^[A-Za-zÄÖÜäöüß-]{2,40}$/; // /api/verify, /api/analyze 와 같은 규칙

/**
 * 화면의 단계.
 *  result  ‘합성어 맞음’으로 판정돼 번역·점수 진단까지 마쳤다
 *  verdict 판정과 번역만 보여 준다(translate): ‘합성어 맞음’이 아니거나, 맞음이지만 분해 비교·점수 진단을 하지 못했다.
 *          translate 가 false 이면 번역도 안 보인다(점검용 링크 check=1)
 */
type Stage =
  | { name: "intro" }
  | { name: "loading"; word: string }
  | { name: "result"; data: AnalyzeResponse; verdict: VerdictLoad }
  | { name: "verdict"; word: string; verdict: VerdictLoad; note: string; failed: boolean; translate: boolean };

/** 분해 비교·점수 진단을 하지 않은 까닭 (판정이 ‘합성어 맞음’이 아닐 때). 번역은 따로 보여 준다 */
function skipNote(v: VerdictLoad): string {
  if (v.status === "off") return "판정을 받지 못해서 분해 비교·점수 진단은 하지 않았어요. run.bat 으로 실행했는지 확인해 주세요.";
  if (callOf(v.data) === "loan") return "외래어라서 분해 비교·점수 진단은 하지 않았어요. 영어·한국어 번역만 보여 드려요.";
  return "합성어로 판정되지 않아서 분해 비교·점수 진단은 하지 않았어요. 영어·한국어 번역만 보여 드려요.";
}

export default function Home() {
  const [stage, setStage] = useState<Stage>({ name: "intro" });
  const [word, setWord] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [collection, setCollection] = useState<Entry[]>([]);
  const busy = useRef(false);

  // verdictOnly: 평가 패널의 ‘칸별 낱말’에서 연 점검용 링크(/?w=낱말&check=1). 판정만 보여 주고 번역·점수 진단은 건너뛴다
  const start = useCallback(async (raw: string, verdictOnly = false) => {
    const w = raw.trim().normalize("NFC");
    if (!w || busy.current) return;
    busy.current = true;
    setWord(w);
    setError(null);
    if (!WORD_RE.test(w)) {
      setError("독일어 단어 하나만 입력해 주세요. (알파벳·ä ö ü ß, 2~40자)");
      setStage({ name: "intro" });
      busy.current = false;
      return;
    }
    setStage({ name: "loading", word: w });
    window.scrollTo({ top: 0 });
    let judged = null as VerdictLoad | null;
    try {
      // 1) 판정을 먼저 받는다. ‘합성어 맞음’일 때만 번역해 점수를 낸다 (틀린 분해를 번역해 비교하면 의미가 없다)
      judged = await loadVerdict(w); // 실패해도 던지지 않는다
      history.replaceState(null, "", `/?w=${encodeURIComponent(w)}${verdictOnly ? "&check=1" : ""}`);
      if (judged.status !== "ok" || judged.data.verdict !== "ok") {
        setStage({ name: "verdict", word: w, verdict: judged, note: skipNote(judged), failed: false, translate: !verdictOnly });
        window.scrollTo({ top: 0 });
        return;
      }
      if (verdictOnly) {
        const note = "점검용 링크라서 번역·분해 비교·점수 진단은 건너뛰었어요.";
        setStage({ name: "verdict", word: w, verdict: judged, note, failed: false, translate: false });
        window.scrollTo({ top: 0 });
        return;
      }

      if (judged.data.route === "scan") {
        // 판정이 직접 찾은 분해(verify/scan.py)다. 번역·점수 진단용 분해기는 이 낱말을 나누지 못했으므로 번역 요청은 건너뛴다
        const note = "합성어로 판정했지만, 분해 비교·점수 진단용 분해기가 이 낱말을 나누지 못해서 판정과 번역만 보여 드려요.";
        setStage({ name: "verdict", word: w, verdict: judged, note, failed: false, translate: true });
        window.scrollTo({ top: 0 });
        return;
      }

      // 2) 번역·점수 진단
      const started = Date.now();
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ word: w }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? "알 수 없는 오류가 났어요.");
      const rest = MIN_LOADING_MS - (Date.now() - started);
      if (rest > 0) await new Promise((r) => setTimeout(r, rest));
      const data = body as AnalyzeResponse;
      if (!data.analysis.isGermanWord) throw new Error(`‘${data.analysis.input}’은(는) 독일어 단어로 보기 어려워요.`);

      // 도감에는 점수가 가장 높은 언어 하나를 담는다
      const best = data.analysis.targets
        .flatMap((t) => {
          const score = data.scores.find((s) => s.lang === t.lang);
          return t.found && score ? [{ target: t, score }] : [];
        })
        .sort((a, b) => b.score.total - a.score.total)[0];
      if (best) {
        setCollection(
          saveEntry({
            word: data.analysis.de.word,
            lang: LANG_CODE[best.target.lang],
            target: best.target.decomposition.word,
            total: best.score.total,
            at: Date.now(),
          }),
        );
      }
      history.replaceState(null, "", `/?w=${encodeURIComponent(data.analysis.de.word)}`);
      setStage({ name: "result", data, verdict: judged });
      window.scrollTo({ top: 0 });
    } catch (e) {
      const message = e instanceof Error ? e.message : "서버에 연결하지 못했어요.";
      if (judged) {
        // 판정은 받았으니 판정 결과는 보여 준다. 번역·점수 진단만 못 한 것이다
        setStage({ name: "verdict", word: w, verdict: judged, note: `분해 비교·점수 진단을 하지 못했어요. ${message}`, failed: true, translate: true });
        window.scrollTo({ top: 0 });
      } else {
        setError(message);
        setStage({ name: "intro" });
      }
    } finally {
      busy.current = false;
    }
  }, []);

  useEffect(() => {
    setCollection(loadCollection());
    fetch("/api/analyze")
      .then((r) => r.json())
      .then((d: { demoMode: boolean }) => setDemoMode(d.demoMode))
      .catch(() => {});
    const params = new URLSearchParams(window.location.search);
    if (params.has("tree")) {
      // 잠시 닫아 둔 단어 트리(/tree)에서 넘어왔다 (next.config.mjs 의 redirects)
      history.replaceState(null, "", "/");
      setError("단어 트리는 잠시 닫아 두었어요. 여기서 합성어를 진단해 보세요.");
      return;
    }
    const shared = params.get("w");
    if (shared) void start(shared, params.has("check"));
  }, [start]);

  function again() {
    history.replaceState(null, "", "/");
    setWord("");
    setError(null);
    setStage({ name: "intro" });
    window.scrollTo({ top: 0 });
  }

  return (
    <main className="app">
      <div className="bg" aria-hidden="true">
        <i className="blob b1" />
        <i className="blob b2" />
        <i className="blob b3" />
      </div>
      <div className="frame">
        {stage.name === "intro" && (
          <Intro
            word={word}
            onWord={setWord}
            onStart={start}
            examples={EXAMPLES}
            collection={collection}
            onClearCollection={() => {
              clearCollection();
              setCollection([]);
            }}
            demoMode={demoMode}
            error={error}
          />
        )}
        {stage.name === "loading" && <Loading word={stage.word} />}
        {stage.name === "result" && <Result data={stage.data} verdict={stage.verdict} onAgain={again} />}
        {stage.name === "verdict" && <VerdictOnly word={stage.word} verdict={stage.verdict} note={stage.note} failed={stage.failed} translate={stage.translate} onAgain={again} />}
      </div>
    </main>
  );
}
