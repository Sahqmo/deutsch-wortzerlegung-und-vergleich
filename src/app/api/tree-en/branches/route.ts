import { fetchBranches, TreeInputError, treeErrorResponse } from "../../../../lib/tree-client";
import { BranchesEnQuerySchema } from "../../../../lib/tree-schema";

export const runtime = "nodejs";

/** GET /api/tree-en/branches?key=port&side=head[&limit=30][&offset=0][&minZipf=0] */
export async function GET(req: Request) {
  const query = BranchesEnQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return treeErrorResponse(new TreeInputError(query.error.issues[0].message), "en");
  try {
    return Response.json(await fetchBranches(query.data, "en"));
  } catch (err) {
    return treeErrorResponse(err, "en");
  }
}
