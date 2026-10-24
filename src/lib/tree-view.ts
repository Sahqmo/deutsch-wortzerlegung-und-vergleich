import type { Branch, TreeSide } from "./tree-schema";

/** 단어 가지치기 트리 화면의 계산 규칙(크기·흐림·글자). 화면(React)과 분리해 테스트한다. 화면은 src/app/(main)/tree/ */

/** 한 번에 보여주는 가지 수(한 쪽). "+N개 더" 를 누를 때마다 이만큼씩 더 보인다 */
export const PAGE_SIZE = 10;

/** 이 빈도(zipf)보다 드문 말은 카드를 흐리게 보인다. 인덱스의 합성어 중 약 1/3 이 여기에 든다 */
export const FAINT_BELOW = 1;

/** 카드 글자 크기(rem)의 범위. 빈도(zipf)가 0 이면 min, ZIPF_TOP 이상이면 max */
const CARD_REM = { min: 0.82, max: 1.5 } as const;
const ZIPF_TOP = 5.5; // 인덱스의 최대 빈도가 5.5 쯤이다

/** 빈도에 비례한 카드 글자 크기. 카드의 안쪽 여백은 em 단위라 글자와 함께 커진다 */
export function cardFontRem(zipf: number): number {
  const t = Math.min(Math.max(Number.isFinite(zipf) ? zipf : 0, 0), ZIPF_TOP) / ZIPF_TOP;
  return Math.round((CARD_REM.min + (CARD_REM.max - CARD_REM.min) * t) * 100) / 100;
}

export const isFaint = (zipf: number) => zipf < FAINT_BELOW;

export const capitalizeFirst = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** 가지선 위에 끼우는 연결요소 카드의 글자. 없으면 null */
export const linkChip = (link: string) => (link ? `-${link}-` : null);

/** 가지 카드의 글자: 오른쪽 가지(head)는 뒷부분이라 앞에 하이픈(-Schirm), 왼쪽 가지(tail)는 앞부분이라 뒤에 하이픈(Stark-) */
export const branchText = (side: TreeSide, part: string) => (side === "head" ? `-${part}` : `${part}-`);

/** 요소 하나의 한 쪽 제목: 오른쪽은 "Regen + …", 왼쪽은 "… + Regen" */
export const sideCaption = (side: TreeSide, label: string) => (side === "head" ? `${label} + …` : `… + ${label}`);

/** 아직 안 보인 가지 수 */
export const remaining = (total: number, loaded: number) => Math.max(total - loaded, 0);

/** 펼칠 수 있는 카드 아래 가지 수의 표시 (카드 모서리의 작은 배지) */
export const formatMore = (n: number) => (n > 99 ? "99+" : String(n));

/** 다음 쪽을 이어 붙인다. 같은 key 가 이미 있으면 먼저 온 것을 둔다 */
export function mergeBranches(existing: Branch[], incoming: Branch[]): Branch[] {
  const seen = new Set(existing.map((b) => b.key));
  return [...existing, ...incoming.filter((b) => !seen.has(b.key) && seen.add(b.key))];
}

/** 카드에 마우스를 올렸을 때 보이는 설명 */
export function branchTitle(b: Branch): string {
  const notes = [`${b.display} · 빈도 지수 ${b.zipf.toFixed(1)}`];
  if (b.source === "corpus") notes.push("사전에는 없고 말뭉치에서만 나온 말이라 덜 확실해요");
  if (b.via === "surface") notes.push("기본형이 아니라 말 모양만 같아서 이어진 가지예요");
  return notes.join("\n");
}
