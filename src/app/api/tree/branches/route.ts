import { fetchBranches, TreeInputError, treeErrorResponse } from "../../../../lib/tree-client";
import { BranchesQuerySchema } from "../../../../lib/tree-schema";

export const runtime = "nodejs";

/** 카드 하나의 한 쪽 한 단계(펼치기·더 보기). GET /api/tree/branches?key=regen&side=head[&limit=30][&offset=0][&noun=true][&minZipf=0] */
export async function GET(req: Request) {
  const query = BranchesQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return treeErrorResponse(new TreeInputError(query.error.issues[0].message));
  try {
    return Response.json(await fetchBranches(query.data));
  } catch (err) {
    return treeErrorResponse(err);
  }
}
