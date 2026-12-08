import { readFile } from "node:fs/promises";
import path from "node:path";
import { EvalSummarySchema, ManualSchema, VerdictSchema, VerifyHealthSchema, type EvalSummary, type Verdict } from "./verify-schema";

/** 서버(라우트 핸들러)에서만 쓴다: 분해 판정 서비스(Python, 포트 8003)를 부르고, 평가 결과 요약 파일을 읽는다. */

const VERIFY_URL = process.env.VERIFY_URL ?? "http://127.0.0.1:8003";
const TIMEOUT_MS = 10_000;
const SUMMARY_PATH = path.join(process.cwd(), "verify", "results", "summary.json");
const MANUAL_PATH = path.join(process.cwd(), "verify", "results", "manual_eval.json");

/** 판정 서비스에 연결하지 못했다 (꺼져 있음) */
export class VerifyUnavailableError extends Error {}
/** 서비스가 입력을 받아들이지 않았다 (422) */
export class VerifyInputError extends Error {}
/** 서비스가 응답했지만 쓸 수 없다 */
export class VerifyFailedError extends Error {}

export async function fetchVerdict(word: string): Promise<Verdict> {
  let res: Response;
  try {
    res = await fetch(`${VERIFY_URL}/verdict?${new URLSearchParams({ word })}`, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: "no-store" });
  } catch {
    throw new VerifyUnavailableError("판정 서비스에 연결하지 못했어요.");
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof body?.detail === "string" ? body.detail : undefined;
    if (res.status === 422) throw new VerifyInputError(detail ?? "입력을 확인해 주세요.");
    throw new VerifyFailedError(detail ?? "판정 중 오류가 났어요.");
  }
  const parsed = VerdictSchema.safeParse(await res.json().catch(() => null));
  if (!parsed.success) {
    console.error("Verify service response failed validation", parsed.error.issues.slice(0, 3));
    throw new VerifyFailedError("판정 결과 형식이 올바르지 않아요.");
  }
  return parsed.data;
}

export async function verifyAlive(): Promise<boolean> {
  try {
    const res = await fetch(`${VERIFY_URL}/health`, { signal: AbortSignal.timeout(1500), cache: "no-store" });
    return res.ok && VerifyHealthSchema.safeParse(await res.json()).success;
  } catch {
    return false;
  }
}

/**
 * 평가 결과 요약 (verify/run_eval.py 가 만든 파일). 없거나 모양이 다르면 null.
 * 사람이 라벨링한 표본의 결과(verify/score_manual.py 가 만든 manual_eval.json)가 있으면 manual 로 붙인다 — 없거나 모양이 다르면 빼고 나머지만 돌려준다.
 */
export async function readEvalSummary(): Promise<EvalSummary | null> {
  try {
    const raw = JSON.parse(await readFile(SUMMARY_PATH, "utf8")) as Record<string, unknown>;
    const manual = await readFile(MANUAL_PATH, "utf8")
      .then((text) => {
        const parsedManual = ManualSchema.safeParse(JSON.parse(text));
        if (!parsedManual.success) console.error("Manual eval failed validation", parsedManual.error.issues.slice(0, 3));
        return parsedManual.success ? parsedManual.data : undefined;
      })
      .catch(() => undefined);
    const parsed = EvalSummarySchema.safeParse({ ...raw, manual });
    if (!parsed.success) console.error("Eval summary failed validation", parsed.error.issues.slice(0, 3));
    return parsed.success ? parsed.data : null;
  } catch {
    return null;
  }
}

/** 오류를 응답으로: { error: 한국어 문장, reason } */
export function verifyErrorResponse(err: unknown): Response {
  const fail = (error: string, status: number, reason: string) => Response.json({ error, reason }, { status });
  if (err instanceof VerifyInputError) return fail(err.message, 400, "input");
  if (err instanceof VerifyUnavailableError) {
    return fail("분해 판정 서비스(Python, 포트 8003)가 꺼져 있어요. run.bat 으로 실행해 주세요. (서비스만 켜려면 verify\\run-verify-service.bat)", 503, "unavailable");
  }
  if (err instanceof VerifyFailedError) return fail(err.message, 502, "failed");
  console.error(err);
  return fail("알 수 없는 오류가 났어요.", 500, "unknown");
}
