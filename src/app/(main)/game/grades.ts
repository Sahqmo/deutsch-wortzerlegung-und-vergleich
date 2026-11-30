import type { Lang, ScorePartKey } from "@/lib/schema";

export const LANG_LABEL: Record<Lang, string> = { en: "영어", ko: "한국어", ja: "일본어" };
export const LANG_CODE: Record<Lang, string> = { en: "EN", ko: "KO", ja: "JA" };
/** 결과 칸 왼쪽 위 [영/한] 전환 버튼에 쓰는 한 글자 이름 */
export const LANG_SHORT: Record<Lang, string> = { en: "영", ko: "한", ja: "일" };

/** 언어마다 고유한 색(globals.css 의 .tone-*): 영어 노랑, 한국어 파랑 */
export const LANG_TONE: Record<Lang, Tone> = { en: "gold", ko: "sky", ja: "pink" };

/** inTotal 이 false 인 지표는 참고용이라 총점에 들어가지 않는다 (점수 공식은 score.ts). 구조·의미 아래에는 하위 항목(PARTS)이 붙는다 */
export const STATS: { key: "structure" | "meaning" | "origin"; label: string; hint: string; inTotal: boolean }[] = [
  {
    key: "structure",
    label: "구조 일치",
    hint: "독일어와 같은 방식으로 짜인 정도예요. 아래 다섯 항목을 배점대로 평균 낸 값이고, 총점의 절반이에요. 이 단어에 해당 없는 항목의 배점은 다른 항목에 나눠 줘요.",
    inTotal: true,
  },
  {
    key: "meaning",
    label: "의미 일치",
    hint: "쪼갠 요소끼리 뜻이 얼마나 짝지어지는지예요. 핵심어 뜻과 수식어 뜻을 배점대로 평균 낸 값이고, 총점의 절반이에요. 번역 근거 없이 자리만 보고 짝지은 것은 0점이에요.",
    inTotal: true,
  },
  {
    key: "origin",
    label: "고유 재료",
    hint: "외래어를 빌리지 않고 그 언어 자체의 재료로 만든 말인지예요. 짜임이 닮았는지와는 별개라서 총점에는 넣지 않고 참고로만 보여줘요.",
    inTotal: false,
  },
];

/** 구조·의미의 하위 항목 이름과 설명 (계산은 score.ts 의 PART_WEIGHTS 와 scoreTarget) */
export const PARTS: Record<ScorePartKey, { label: string; hint: string }> = {
  kind: {
    label: "짜임 종류",
    hint: "합성어↔합성어처럼 단어를 만든 방식이 같은지예요. 대응어가 한 덩어리 단일어면 요소를 쌓은 말이 아니라서 거의 0점이에요.",
  },
  units: {
    label: "요소 대응",
    hint: "독일어 요소 하나가 대응어 요소 하나와 1:1로 짝지어지는지예요. 여러 요소가 한 단어로 통째로 합쳐지거나, 짝 없는 요소가 남거나 더 붙으면 낮아져요.",
  },
  headSlot: {
    label: "핵심어 자리",
    hint: "독일어의 핵심어(맨 뒤 어근, Kühlschrank 의 Schrank)가 대응어의 핵심어와 짝인지예요. 다른 요소와 통째로 합쳐진 짝이면 절반이에요.",
  },
  suffix: {
    label: "접사 평행",
    hint: "독일어에 파생 접미사(-er 등)가 있을 때 대응어도 접미사(사 등)로 받는지예요. 독일어에 접미사가 없으면 따지지 않아요.",
  },
  order: {
    label: "순서",
    hint: "짝지어진 요소들이 독일어와 같은 순서인지예요. 짝이 둘 이상일 때만 따져요.",
  },
  headMeaning: {
    label: "핵심어 뜻",
    hint: "핵심어와 그 짝의 뜻이 같은지예요(같음 1, 비슷함 절반). 통째로 합쳐진 짝은 요소끼리 뜻을 나눠 갖고, 영어 번역을 거쳐서만 확인된 짝은 85%, 철자로만 확인된 짝은 60%만 쳐요.",
  },
  modifierMeaning: {
    label: "수식어 뜻",
    hint: "핵심어 앞 요소(Kühl 등)들의 뜻이 같은지예요. 세는 방식은 핵심어 뜻과 같고, 수식어가 없는 단어는 따지지 않아요.",
  },
};

export type Tone = "gold" | "pink" | "mint" | "sky" | "lilac" | "gray";

export interface Grade {
  title: string;
  mark: string; // 등급 기호(이모지 대신 단정한 도형)
  de: string; // 독일어 부제
  tone: Tone;
  line: string;
}

export function gradeOf(total: number): Grade {
  if (total >= 90) return { title: "거의 같음", mark: "★", de: "Nahezu gleich gebaut", tone: "gold", line: "요소의 수·순서·뜻이 거의 그대로 대응해요." };
  if (total >= 75) return { title: "많이 닮음", mark: "◆", de: "Stark ähnlich", tone: "pink", line: "대부분의 요소가 뜻과 자리 모두 대응해요." };
  if (total >= 60) return { title: "꽤 닮음", mark: "●", de: "Ähnlich", tone: "mint", line: "대응하는 요소가 많지만 다른 부분도 있어요." };
  if (total >= 45) return { title: "일부만 닮음", mark: "▲", de: "Teilweise ähnlich", tone: "sky", line: "대응하는 요소와 그렇지 않은 요소가 섞여 있어요." };
  if (total >= 30) return { title: "조금 닮음", mark: "■", de: "Wenig ähnlich", tone: "lilac", line: "한두 요소만 대응해요." };
  return { title: "다른 짜임", mark: "○", de: "Anders gebaut", tone: "gray", line: "요소를 나누는 방식이나 뜻이 거의 대응하지 않아요." };
}

export const RELATION: Record<string, { sign: string; label: string }> = {
  same: { sign: "=", label: "같음" },
  related: { sign: "≈", label: "비슷" },
  added: { sign: "+", label: "추가" },
  missing: { sign: "−", label: "없음" },
};
