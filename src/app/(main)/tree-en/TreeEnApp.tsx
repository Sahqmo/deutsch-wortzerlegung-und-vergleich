"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { loadStatus, loadTree } from "@/lib/tree-fetch";
import type { TreeResponse, TreeServiceStatus } from "@/lib/tree-schema";
import { TreeLoading } from "../tree/TreeLoading";
import { TreeEnIntro } from "./TreeEnIntro";
import { TreeEnView } from "./TreeEnView";
import "../tree/tree.css";

/** 영어 트리 (독일어 /tree 의 TreeApp 을 복사해 API·문구만 바꾼 것). 캔버스·엔진은 독일어 트리와 같이 쓴다 */

const API = "/api/tree-en";
const PATH = "/tree-en";
const EXAMPLES = ["port", "transportation", "spect", "unhappiness"];
const MIN_LOADING_MS = 1400;

type Stage = { name: "intro" } | { name: "loading"; word: string } | { name: "tree"; data: TreeResponse };

export function TreeEnApp() {
  const [stage, setStage] = useState<Stage>({ name: "intro" });
  const [word, setWord] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [service, setService] = useState<TreeServiceStatus | null>(null);
  const busy = useRef(false);

  const start = useCallback(async (raw: string) => {
    const w = raw.trim();
    if (!w || busy.current) return;
    busy.current = true;
    setWord(w);
    setError(null);
    setStage({ name: "loading", word: w });
    window.scrollTo({ top: 0 });
    try {
      const started = Date.now();
      const data = await loadTree(w, undefined, API);
      const rest = MIN_LOADING_MS - (Date.now() - started);
      if (rest > 0) await new Promise((r) => setTimeout(r, rest));
      history.replaceState(null, "", `${PATH}?w=${encodeURIComponent(data.word)}`);
      setStage({ name: "tree", data });
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(e instanceof Error ? e.message : "서버에 연결하지 못했어요.");
      setStage({ name: "intro" });
    } finally {
      busy.current = false;
    }
  }, []);

  useEffect(() => {
    const ctl = new AbortController();
    loadStatus(ctl.signal, API).then(setService, () => {});
    const shared = new URLSearchParams(window.location.search).get("w");
    if (shared) void start(shared);
    return () => ctl.abort();
  }, [start]);

  function again() {
    history.replaceState(null, "", PATH);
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
      <div className={stage.name === "tree" ? "tree-frame" : "frame"}>
        {stage.name === "intro" && <TreeEnIntro word={word} onWord={setWord} onStart={start} examples={EXAMPLES} service={service} error={error} />}
        {stage.name === "loading" && <TreeLoading word={stage.word} />}
        {stage.name === "tree" && <TreeEnView key={stage.data.word} data={stage.data} api={API} onAgain={again} onSearch={start} />}
      </div>
    </main>
  );
}
