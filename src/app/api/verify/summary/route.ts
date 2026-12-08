import { readEvalSummary } from "../../../../lib/verify-client";

export const runtime = "nodejs";

/** 판정의 평가 결과(confusion matrix · 지표). verify/run_eval.py 가 만든 verify/results/summary.json 을 그대로 돌려준다. GET /api/verify/summary */
export async function GET() {
  const summary = await readEvalSummary();
  if (!summary) {
    return Response.json({ error: "평가 결과 파일(verify/results/summary.json)이 아직 없어요. verify/run_eval.py 를 돌리면 생겨요." }, { status: 404 });
  }
  return Response.json(summary);
}
