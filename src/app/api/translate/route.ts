// 상대 경로로 가져온다 (verify 라우트와 같은 이유: vitest 에는 '@/' 별칭 설정이 없다).
import { NlpFailedError, NlpUnavailableError } from "../../../lib/nlp-client";
import { fetchTranslation } from "../../../lib/translate-client";
import { TranslateQuerySchema } from "../../../lib/translate-schema";

export const runtime = "nodejs";
export const maxDuration = 60;

// /api/analyze 와 같은 규칙의 IP별 호출 제한(메모리). 번역기에 닿는 요청이라 같이 보호한다.
// 개발 서버에서는 꺼 두고, 켜려면 RATE_LIMIT_PER_HOUR 를 지정한다. 배포(production)에서는 기본 60회.
const hits = new Map<string, number[]>();
function rateLimited(ip: string): boolean {
  const configured = process.env.RATE_LIMIT_PER_HOUR;
  if (configured === undefined && process.env.NODE_ENV !== "production") return false;
  const limit = Number(configured ?? 60);
  const now = Date.now();
  const recent = (hits.get(ip) ?? []).filter((t) => now - t < 3_600_000);
  const limited = recent.length >= limit;
  if (!limited) recent.push(now);
  hits.set(ip, recent);
  return limited;
}

const fail = (error: string, status: number) => Response.json({ error }, { status });

/** 독일어 낱말의 영어·한국어 번역만 돌려준다(분해·점수 없음). GET /api/translate?word=Regenschirm */
export async function GET(req: Request) {
  const query = TranslateQuerySchema.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!query.success) return fail(query.error.issues[0].message, 400);

  const ip = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "local";
  if (rateLimited(ip)) return fail("잠시 후 다시 시도해 주세요. (시간당 호출 제한)", 429);

  try {
    return Response.json(await fetchTranslation(query.data.word.normalize("NFC")));
  } catch (err) {
    if (err instanceof NlpUnavailableError) return fail("분석 서비스(Python, 포트 8000)가 꺼져 있어요. run.bat 으로 실행해 주세요.", 503);
    if (err instanceof NlpFailedError) return fail(err.message, err.status === 422 ? 400 : 502);
    console.error(err);
    return fail("알 수 없는 오류가 났어요.", 500);
  }
}
