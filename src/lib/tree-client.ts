import type { z } from "zod";
import {
  BranchesResponseSchema,
  RankResponseSchema,
  TreeHealthSchema,
  type RankResponse,
  TreeResponseSchema,
  type BranchesQuery,
  type BranchesResponse,
  type TreeQuery,
  type TreeResponse,
  type TreeServiceStatus,
} from "./tree-schema";

const TREE_URL = process.env.TREE_URL ?? "http://127.0.0.1:8001";
const TREE_EN_URL = process.env.TREE_EN_URL ?? "http://127.0.0.1:8002";

/** 어느 트리의 서비스인가: de = 독일어(8001), en = 영어(8002). 응답 모양은 같다 */
export type TreeLang = "de" | "en";
const urlOf = (lang: TreeLang) => (lang === "en" ? TREE_EN_URL : TREE_URL);
const TIMEOUT_MS = 10_000;

/** 조회 서비스(Python)에 연결하지 못했다 (꺼져 있음) */
export class TreeUnavailableError extends Error {}
/** 서비스가 입력을 받아들이지 않았다 (422). message 는 화면에 그대로 보여줄 수 있는 한국어 문장 */
export class TreeInputError extends Error {}
/** 서비스가 응답했지만 쓸 수 없다: 인덱스 없음(503), 서버 오류, 응답 형식 불일치(502) */
export class TreeFailedError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Params = Record<string, string | number | boolean>;

async function getJson<S extends z.ZodType>(path: string, params: Params, schema: S, lang: TreeLang = "de"): Promise<z.output<S>> {
  const url = `${urlOf(lang)}${path}?${new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))}`;
  let res: Response;
  try {
    res = await fetch(url, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: "no-store" });
  } catch {
    throw new TreeUnavailableError("단어 트리 서비스에 연결하지 못했어요.");
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof body?.detail === "string" ? body.detail : undefined;
    if (res.status === 422) throw new TreeInputError(detail ?? "입력을 확인해 주세요.");
    throw new TreeFailedError(detail ?? "단어 트리 조회 중 오류가 났어요.", res.status);
  }
  const parsed = schema.safeParse(await res.json().catch(() => null));
  if (!parsed.success) {
    console.error("Tree service response failed validation", parsed.error.issues.slice(0, 3));
    throw new TreeFailedError("단어 트리 결과 형식이 올바르지 않아요.", 502);
  }
  return parsed.data;
}

/** 서비스의 쿼리 이름(min_zipf)과 화면 쪽 이름(minZipf)이 다르다 */
const common = (q: Pick<TreeQuery, "limit" | "noun" | "minZipf">): Params => ({ limit: q.limit, noun: q.noun, min_zipf: q.minZipf });

export function fetchTree(q: TreeQuery, lang: TreeLang = "de"): Promise<TreeResponse> {
  return getJson("/tree", { word: q.word, ...common(q) }, TreeResponseSchema, lang);
}

export function fetchBranches(q: BranchesQuery, lang: TreeLang = "de"): Promise<BranchesResponse> {
  const params: Params = { key: q.key, side: q.side, offset: q.offset, ...common(q) };
  if (q.also.length > 0) params.also = q.also.join(",");
  return getJson("/branches", params, BranchesResponseSchema, lang);
}

/** 합성어가 요소마다의 가지 목록에서 몇 번째로 흔한가 (메인 화면의 블록 클릭용, 독일어 트리만) */
export function fetchRank(word: string): Promise<RankResponse> {
  return getJson("/rank", { word, noun: true }, RankResponseSchema);
}

/** 서비스가 떠 있는지, 인덱스가 준비됐는지 (입력 화면의 안내용) */
export async function treeStatus(lang: TreeLang = "de"): Promise<TreeServiceStatus> {
  try {
    const res = await fetch(`${urlOf(lang)}/health`, { signal: AbortSignal.timeout(1500), cache: "no-store" });
    const parsed = res.ok ? TreeHealthSchema.safeParse(await res.json()) : null;
    return { alive: !!parsed?.success, index: !!parsed?.success && parsed.data.index };
  } catch {
    return { alive: false, index: false };
  }
}

/** 오류를 응답으로: { error: 한국어 문장, reason } 와 상태 코드. reason 은 화면이 안내를 고르는 데 쓴다 */
export function treeErrorResponse(err: unknown, lang: TreeLang = "de"): Response {
  const fail = (error: string, status: number, reason: string) => Response.json({ error, reason }, { status });
  if (err instanceof TreeInputError) return fail(err.message, 400, "input");
  if (err instanceof TreeUnavailableError) {
    if (lang === "en") return fail("영어 단어 트리 서비스(Python, 포트 8002)가 꺼져 있어요. run.bat 으로 실행해 주세요. (서비스만 켜려면 tree_en\\run-tree-en-service.bat)", 503, "unavailable");
    return fail("단어 트리 서비스(Python, 포트 8001)가 꺼져 있어요. run.bat 으로 실행해 주세요. (서비스만 켜려면 tree\\run-tree-service.bat)", 503, "unavailable");
  }
  if (err instanceof TreeFailedError) {
    return err.status === 503 ? fail(err.message, 503, "no-index") : fail(err.message, 502, "failed");
  }
  console.error(err);
  return fail("알 수 없는 오류가 났어요.", 500, "unknown");
}
