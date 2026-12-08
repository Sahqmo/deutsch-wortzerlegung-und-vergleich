// 상대 경로로 가져온다 (트리 라우트와 같은 이유: vitest 에는 '@/' 별칭 설정이 없다).
import { fetchVerdict, VerifyInputError, verifyErrorResponse } from "../../../lib/verify-client";
import { VerifyQuerySchema } from "../../../lib/verify-schema";

export const runtime = "nodejs";

/** 입력한 낱말이 정말 합성어인가를 판정한다(나눈 요소가 모두 실제 단어이고 핵어가 명사인가 + 글자 통계로만 나눈 분해에는 낱말 전체 검사). GET /api/verify?word=Regenschirm */
export async function GET(req: Request) {
  const query = VerifyQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return verifyErrorResponse(new VerifyInputError(query.error.issues[0].message));
  try {
    return Response.json(await fetchVerdict(query.data.word.normalize("NFC")));
  } catch (err) {
    return verifyErrorResponse(err);
  }
}
