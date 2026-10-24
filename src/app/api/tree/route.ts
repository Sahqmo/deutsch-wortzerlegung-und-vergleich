// 상대 경로로 가져온다: vitest 에는 '@/' 별칭 설정이 없어서, 이 라우트 파일을 테스트에서 직접 불러올 수 있게 한다.
import { fetchTree, TreeInputError, treeErrorResponse } from "../../../lib/tree-client";
import { TreeQuerySchema } from "../../../lib/tree-schema";

export const runtime = "nodejs";

/** 단어 하나를 요소로 나누고 요소마다 좌우 첫 가지를 돌려준다. GET /api/tree?word=Regenschirm[&limit=30][&noun=true][&minZipf=0] */
export async function GET(req: Request) {
  const query = TreeQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return treeErrorResponse(new TreeInputError(query.error.issues[0].message));
  try {
    return Response.json(await fetchTree(query.data));
  } catch (err) {
    return treeErrorResponse(err);
  }
}
