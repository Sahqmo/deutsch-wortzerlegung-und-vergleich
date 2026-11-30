import type { Branch, TreeSide } from "./tree-schema";

/** 단어 가지치기 트리 화면의 계산 규칙(크기·흐림·글자). 화면(React)과 분리해 테스트한다. 화면은 src/app/(main)/tree/ */

/** 한 번에 보여주는 가지 수(한 쪽). "+N개 더" 를 누를 때마다 이만큼씩 더 보인다 */
export const PAGE_SIZE = 10;

/** 이 빈도(zipf)보다 드문 말은 카드를 흐리게 보인다. 인덱스의 합성어 중 약 1/3 이 여기에 든다 */
export const FAINT_BELOW = 1;

/**
 * 카드 글자 크기. 가장 큰 크기 = **가운데 요소 카드와 같은 크기**, 가장 작은 크기 = FLOOR_REM.
 * 열에서 가장 흔한 말(첫 카드)이 가장 큰 크기이고, 열의 최고 빈도보다 SIZE_SPAN 이상 드문 말은 모두 가장 작다. 그 사이는 빈도(로그)에 비례한다.
 * 가운데 카드의 글자 크기는 화면 폭에 따라 달라지므로(CSS clamp) rem 숫자가 아니라 CSS 변수 --tree-center-size 를 참조해서 늘 정확히 같게 맞춘다.
 */
export const FLOOR_REM = 0.8;

/** 열의 최고 빈도(zipf, 로그 척도)보다 이만큼 드물면 가장 작은 크기. 1.5 ≈ 30배 드문 말 */
export const SIZE_SPAN = 1.5;

/** 열의 최고 빈도가 이보다 낮으면(아주 드문 말뿐인 열) 맨 위 카드도 가운데 카드보다 작게 둔다. 그런 열이 가운데 카드만 한 카드로 가득해지지 않게 */
const RARE_TOP = 2;
const RARE_REACH = 0.55;

/**
 * 카드 크기의 상대값: 0 = 가장 작은 크기, 1 = 가운데 카드와 같은 크기.
 * columnTop 은 열의 첫 카드의 빈도다(열은 빈도 순이라 "더 보기"로 늘어나도 바뀌지 않는다 → 이미 보이는 카드의 크기가 흔들리지 않는다).
 */
export function cardScale(zipf: number, columnTop: number): number {
  const rel = relativeFrequency(zipf, columnTop);
  if (rel === 0) return 0;
  const top = Math.max(Number.isFinite(columnTop) ? columnTop : 0, zipf);
  const reach = top >= RARE_TOP ? 1 : RARE_REACH + (1 - RARE_REACH) * (top / RARE_TOP);
  return Math.round(rel * reach * 1000) / 1000;
}

/**
 * 열 안에서의 상대 빈도 0~1: 열에서 가장 흔한 말 = 1, SIZE_SPAN 이상 드문 말 = 0 (코퍼스에 없는 말도 0). 카드 크기와 달리 "드문 열이면 맨 위 카드도 작게" 같은 보정은 없다.
 * 캔버스에서 카드를 부모 곁에 얼마나 가깝게 놓을지에 쓴다.
 */
export function relativeFrequency(zipf: number, columnTop: number): number {
  const z = Number.isFinite(zipf) ? Math.max(zipf, 0) : 0;
  if (z <= 0) return 0;
  const top = Math.max(Number.isFinite(columnTop) ? columnTop : 0, z);
  return Math.round(Math.min(Math.max((z - (top - SIZE_SPAN)) / SIZE_SPAN, 0), 1) * 1000) / 1000;
}

/**
 * 가지가 한 단계 더 뻗을 때마다 카드 크기의 상한(= 그 열에서 가장 흔한 카드의 크기)이 이 비율씩 줄어든다.
 * 1단계(가운데 카드에서 처음 뻗은 가지)가 가운데 카드의 LEVEL_RATIO 배, 2단계는 그것의 LEVEL_RATIO 배 … 그래서 깊이 들어갈수록 카드가 조금씩 작아진다.
 * 가장 작은 크기(FLOOR_REM)보다 작아지지는 않는다(6단계쯤부터 모든 카드가 같은 최소 크기).
 */
export const LEVEL_RATIO = 0.85;
export const levelFactor = (level: number) => Math.round(LEVEL_RATIO ** Math.max(Math.floor(level) || 1, 1) * 10000) / 10000;

/** 카드의 font-size(CSS 값). 카드의 안쪽 여백은 em 단위라 카드 전체가 글자와 함께 커진다 */
export const cardFontSize = (zipf: number, columnTop: number, level = 1) =>
  `calc(${FLOOR_REM}rem + (max(var(--tree-center-size) * ${levelFactor(level)}, ${FLOOR_REM}rem) - ${FLOOR_REM}rem) * ${cardScale(zipf, columnTop)})`;

export const isFaint = (zipf: number) => zipf < FAINT_BELOW;

/** 가지를 펼쳤을 때 나머지 카드(열린 갈래의 끝 카드·그 자식·가운데 카드가 아닌 것, tree-graph 의 isShrunk)의 크기 비율. 접으면 원래 크기 */
export const DIM_SCALE = 0.72;

/** 카드 글자 크기(cardFontSize)에 작게 보일지를 반영한다. 여백이 em 이라 카드 전체가 같은 비율로 줄어든다 */
export const shownFontSize = (fontSize: string, shrunk: boolean) => (shrunk ? `calc(${fontSize} * ${DIM_SCALE})` : fontSize);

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
