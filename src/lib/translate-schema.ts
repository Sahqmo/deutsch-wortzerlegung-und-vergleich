import { z } from "zod";

/**
 * 번역만 돌려주는 분석 서비스의 응답(nlp/server.py 의 GET /translate).
 * 분해·정렬·점수 없이 독일어 낱말의 영어·한국어 번역만 담는다. 합성어로 판정되지 않은 낱말에도 번역은 보여 주려고 만들었다.
 * source: wiktionary = 독일어판 Wiktionary 번역표에서 찾음, translator = 번역기가 준 것, null = 못 찾음.
 */
export const TranslationLangSchema = z.object({
  text: z.string().nullable(),
  alternatives: z.array(z.string()),
  source: z.enum(["wiktionary", "translator"]).nullable(),
});

export const TranslationSchema = z.object({
  word: z.string(),
  en: TranslationLangSchema,
  ko: TranslationLangSchema,
});

export type TranslationLang = z.infer<typeof TranslationLangSchema>;
export type Translation = z.infer<typeof TranslationSchema>;

export const TranslateQuerySchema = z.object({
  word: z
    .string()
    .trim()
    .regex(/^[A-Za-zÄÖÜäöüß-]{2,40}$/, "독일어 단어 하나만 입력해 주세요. (알파벳·ä ö ü ß, 2~40자)"),
});
