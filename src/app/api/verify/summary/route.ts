import { readEvalSummary } from "../../../../lib/verify-client";

export const runtime = "nodejs";

/** 판정의 평가 결과(confusion matrix · 지표). verify/results/summary.json 을 그대로 돌려준다. GET /api/verify/summary */
export async function GET() {
  const summary = await readEvalSummary();
  if (!summary) {
    return Response.json({ error: "평가 결과 파일(verify/results/summary.json)이 없어요. 평가 스크립트는 verify/README.md 의 안내를 보세요." }, { status: 404 });
  }
  return Response.json(summary);
}
