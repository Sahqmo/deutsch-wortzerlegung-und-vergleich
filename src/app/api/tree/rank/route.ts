import { fetchRank, TreeInputError, treeErrorResponse } from "../../../../lib/tree-client";
import { RankQuerySchema } from "../../../../lib/tree-schema";

export const runtime = "nodejs";

/** 진단한 합성어가 요소마다의 트리 가지 목록에서 몇 번째로 흔한가. GET /api/tree/rank?word=Kugelschreiber */
export async function GET(req: Request) {
  const query = RankQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return treeErrorResponse(new TreeInputError(query.error.issues[0].message));
  try {
    return Response.json(await fetchRank(query.data.word));
  } catch (err) {
    return treeErrorResponse(err);
  }
}
