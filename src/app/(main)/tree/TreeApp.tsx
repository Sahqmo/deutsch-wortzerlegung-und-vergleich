"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { loadStatus, loadTree } from "@/lib/tree-fetch";
import type { TreeResponse, TreeServiceStatus } from "@/lib/tree-schema";
import { TreeIntro } from "./TreeIntro";
import { TreeLoading } from "./TreeLoading";
import { TreeView } from "./TreeView";
import "./tree.css";

const EXAMPLES = ["Regen", "Schirm", "Krankenhaus", "Regenschirmständer"];
const MIN_LOADING_MS = 1400; // 로딩 연출이 보일 최소 시간 (조회 자체는 수십 ms 라서 그냥 두면 깜빡이고 지나간다)

type Stage = { name: "intro" } | { name: "loading"; word: string } | { name: "tree"; data: TreeResponse };

export function TreeApp() {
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
      const data = await loadTree(w);
      const rest = MIN_LOADING_MS - (Date.now() - started);
      if (rest > 0) await new Promise((r) => setTimeout(r, rest));
      history.replaceState(null, "", `/tree?w=${encodeURIComponent(data.word)}`);
      setStage({ name: "tree", data });
      window.scrollTo({ top: 0 });
    } catch (e) {
      // 오류(입력 규칙 위반, 서비스 꺼짐 …)는 로딩 연출을 기다리지 않고 바로 입력 화면으로 돌아가 이유를 보여 준다
      setError(e instanceof Error ? e.message : "서버에 연결하지 못했어요.");
      setStage({ name: "intro" });
    } finally {
      busy.current = false;
    }
  }, []);

  useEffect(() => {
    const ctl = new AbortController();
    loadStatus(ctl.signal).then(setService, () => {});
    const shared = new URLSearchParams(window.location.search).get("w");
    if (shared) void start(shared);
    return () => ctl.abort();
  }, [start]);

  function again() {
    history.replaceState(null, "", "/tree");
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
      {/* 입력·로딩 화면은 기존 화면과 같은 폭(frame), 트리 화면은 가지가 뻗을 자리가 필요해서 넓게(tree-frame) */}
      <div className={stage.name === "tree" ? "tree-frame" : "frame"}>
        {stage.name === "intro" && <TreeIntro word={word} onWord={setWord} onStart={start} examples={EXAMPLES} service={service} error={error} />}
        {stage.name === "loading" && <TreeLoading word={stage.word} />}
        {stage.name === "tree" && <TreeView key={stage.data.word} data={stage.data} onAgain={again} onSearch={start} />}
      </div>
    </main>
  );
}
