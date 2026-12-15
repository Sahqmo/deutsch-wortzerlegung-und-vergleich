"use client";

import { useEffect, useState } from "react";
import type { Translation, TranslationLang } from "@/lib/translate-schema";
import "./verify.css";

/**
 * 영어·한국어 번역만 보여 주는 카드(분해 비교·점수 없음). 합성어로 판정되지 않은 낱말에도 번역은 보여 준다.
 * 번역은 독일어판 Wiktionary 번역표에 있으면 그것(‘사전’), 없으면 번역기(‘번역기’)다. 영어·한국어를 따로 정한다.
 */

type Load = { status: "loading" } | { status: "ok"; data: Translation } | { status: "error"; message: string };

const ROWS = [
  { lang: "en", name: "영어", de: "Englisch" },
  { lang: "ko", name: "한국어", de: "Koreanisch" },
] as const;

const SOURCE_LABEL = { wiktionary: "사전", translator: "번역기" } as const;

function Row({ name, de, value }: { name: string; de: string; value: TranslationLang }) {
  return (
    <div className="vf-tr-row">
      <dt>
        {name} <span className="de-tag">{de}</span>
      </dt>
      <dd>
        {value.text ? (
          <>
            <strong className="vf-tr-text">{value.text}</strong>
            {value.source && (
              <span className="vf-tr-src" data-source={value.source}>
                {SOURCE_LABEL[value.source]}
              </span>
            )}
            {value.alternatives.length > 0 && <span className="vf-tr-alt">다른 후보: {value.alternatives.join(", ")}</span>}
          </>
        ) : (
          <span className="vf-tr-none">대응어를 찾지 못했어요.</span>
        )}
      </dd>
    </div>
  );
}

export function TranslationCard({ word }: { word: string }) {
  const [load, setLoad] = useState<Load>({ status: "loading" });

  useEffect(() => {
    let alive = true;
    setLoad({ status: "loading" });
    fetch(`/api/translate?word=${encodeURIComponent(word)}`, { cache: "no-store" })
      .then(async (res) => {
        const body = await res.json().catch(() => null);
        if (!res.ok) throw new Error(typeof body?.error === "string" ? body.error : "번역을 가져오지 못했어요.");
        return body as Translation;
      })
      .then((data) => {
        if (alive) setLoad({ status: "ok", data });
      })
      .catch((e) => {
        if (alive) setLoad({ status: "error", message: e instanceof Error ? e.message : "번역을 가져오지 못했어요." });
      });
    return () => {
      alive = false;
    };
  }, [word]);

  return (
    <section className="vf-tr" aria-labelledby="vf-tr-title">
      <p id="vf-tr-title" className="mini-title">
        번역 <span className="de-tag">Übersetzung</span>
      </p>
      {load.status === "ok" ? (
        <dl className="vf-tr-list">
          {ROWS.map((r) => (
            <Row key={r.lang} name={r.name} de={r.de} value={load.data[r.lang]} />
          ))}
        </dl>
      ) : (
        <p className={load.status === "error" ? "alert" : "muted"} role={load.status === "error" ? "alert" : "status"}>
          {load.status === "error" ? load.message : "번역을 불러오는 중이에요…"}
        </p>
      )}
    </section>
  );
}
