import { treeStatus } from "../../../../lib/tree-client";

export const runtime = "nodejs";

/** 입력 화면이 조회 서비스 상태를 알 수 있게 한다: { alive, index } */
export async function GET() {
  return Response.json(await treeStatus());
}
