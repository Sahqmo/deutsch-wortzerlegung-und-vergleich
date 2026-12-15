import { NlpFailedError, NlpUnavailableError } from "./nlp-client";
import { TranslationSchema, type Translation } from "./translate-schema";

/** 서버(라우트 핸들러)에서만 쓴다: Python 분석 서비스(포트 8000)의 번역만 하는 엔드포인트를 부른다. */

const NLP_URL = process.env.NLP_URL ?? "http://127.0.0.1:8000";

export async function fetchTranslation(word: string): Promise<Translation> {
  let res: Response;
  try {
    res = await fetch(`${NLP_URL}/translate?${new URLSearchParams({ word })}`, { signal: AbortSignal.timeout(30_000), cache: "no-store" });
  } catch {
    throw new NlpUnavailableError("분석 서비스에 연결하지 못했어요.");
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    throw new NlpFailedError(typeof body?.detail === "string" ? body.detail : "번역 중 오류가 났어요.", res.status);
  }
  const parsed = TranslationSchema.safeParse(await res.json().catch(() => null));
  if (!parsed.success) {
    console.error("Translate response failed validation", parsed.error.issues.slice(0, 3));
    throw new NlpFailedError("번역 결과 형식이 올바르지 않아요.", 502);
  }
  return parsed.data;
}
