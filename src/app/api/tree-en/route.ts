// 영어 트리(/tree-en). 독일어 /api/tree 와 같은 응답 모양이고, 영어 조회 서비스(포트 8002)를 부른다.
import { fetchTree, TreeInputError, treeErrorResponse } from "../../../lib/tree-client";
import { TreeEnQuerySchema } from "../../../lib/tree-schema";

export const runtime = "nodejs";

/** GET /api/tree-en?word=transportation[&limit=30][&minZipf=0] */
export async function GET(req: Request) {
  const query = TreeEnQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return treeErrorResponse(new TreeInputError(query.error.issues[0].message), "en");
  try {
    return Response.json(await fetchTree(query.data, "en"));
  } catch (err) {
    return treeErrorResponse(err, "en");
  }
}
