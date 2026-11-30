import { PAGE_SIZE } from "./tree-view";
import type { BranchesResponse, TreeElement, TreeResponse, TreeServiceStatus, TreeSide } from "./tree-schema";

/** 브라우저에서 /api/tree… 를 부른다. 응답은 서버(Next 라우트)가 이미 스키마로 검증했으므로 다시 검증하지 않는다. */

/** 화면에 그대로 보여줄 수 있는 한국어 문장(message)과, 안내를 고르는 데 쓰는 reason(input · unavailable · no-index · failed · network …) */
export class TreeApiError extends Error {
  constructor(
    message: string,
    readonly reason: string,
  ) {
    super(message);
  }
}

async function getJson<T>(path: string, params: Record<string, string | number>, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${path}?${new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))}`, { signal });
  } catch (err) {
    if (signal?.aborted) throw err; // 호출한 쪽이 취소한 것이라 오류 안내를 만들지 않는다
    throw new TreeApiError("서버에 연결하지 못했어요.", "network");
  }
  const body = (await res.json().catch(() => null)) as (T & { error?: string; reason?: string }) | null;
  if (!res.ok || body === null) {
    throw new TreeApiError(body?.error ?? "알 수 없는 오류가 났어요.", body?.reason ?? "unknown");
  }
  return body;
}

/** 입력 단어를 요소로 나누고 요소마다 좌우 첫 가지(PAGE_SIZE개)를 받는다 */
/** api: 어느 트리의 API 인가 (독일어 /api/tree, 영어 /api/tree-en) */
export const loadTree = (word: string, signal?: AbortSignal, api = "/api/tree") => getJson<TreeResponse>(api, { word, limit: PAGE_SIZE }, signal);

/**
 * 카드 하나의 한 쪽 가지를 offset 부터 PAGE_SIZE 개.
 * 요소 카드(맨 안쪽)는 키가 여럿일 수 있어서(kranke · krank) 첫 쪽과 같은 목록이 이어지도록 나머지 키를 also 로 함께 보낸다.
 */
export const loadBranches = (key: string, side: TreeSide, offset: number, also: string[] = [], signal?: AbortSignal, api = "/api/tree") =>
  getJson<BranchesResponse>(`${api}/branches`, { key, side, limit: PAGE_SIZE, offset, ...(also.length > 0 ? { also: also.join(",") } : {}) }, signal);

/** 조회 서비스가 떠 있는지, 인덱스가 있는지 (입력 화면의 안내용). 실패하면 꺼진 것으로 본다 */
export async function loadStatus(signal?: AbortSignal, api = "/api/tree"): Promise<TreeServiceStatus> {
  try {
    return await getJson<TreeServiceStatus>(`${api}/health`, {}, signal);
  } catch (err) {
    if (signal?.aborted) throw err;
    return { alive: false, index: false };
  }
}

/** 요소 카드의 other keys: 첫 키 말고 함께 조회한 키들 */
export const alsoKeys = (el: Pick<TreeElement, "keys">) => el.keys.slice(1);
