/** 가지치기 트리 캔버스의 카메라(확대·이동) 계산. 화면(DOM)과 분리해 테스트한다. 화면은 src/app/(main)/tree/ */

/** 화면 좌표 = 세계 좌표 × k + (x, y). 세계의 원점(0, 0)은 가운데 단어의 중심이다 */
export interface Camera {
  x: number;
  y: number;
  k: number;
}

/** 세계 좌표의 사각형 */
export interface Box {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

export const K_MIN = 0.15;
export const K_MAX = 2.5;

export const clampK = (k: number) => Math.min(Math.max(Number.isFinite(k) ? k : 1, K_MIN), K_MAX);

/** 화면 크기 (w × h) 의 한가운데에 세계 원점을 놓는다 */
export const centered = (w: number, h: number, k = 1): Camera => ({ x: w / 2, y: h / 2, k: clampK(k) });

/** 화면의 (sx, sy) 아래에 있는 세계의 점을 그대로 둔 채 factor 배로 확대·축소한다 */
export function zoomAt(cam: Camera, factor: number, sx: number, sy: number): Camera {
  const k = clampK(cam.k * (Number.isFinite(factor) && factor > 0 ? factor : 1));
  const r = k / cam.k;
  return { k, x: sx - (sx - cam.x) * r, y: sy - (sy - cam.y) * r };
}

/**
 * 휠 한 번(deltaY)의 확대 배율. 마우스 휠 한 칸(100px)이 약 15%.
 * 트랙패드 핀치는 ctrlKey 와 함께 오고 값이 작아서 더 크게 반영한다. 한 번에 너무 확 변하지 않게 상한을 둔다.
 */
export function wheelFactor(deltaY: number, deltaMode: number, ctrlKey: boolean): number {
  const px = deltaMode === 1 ? deltaY * 16 : deltaMode === 2 ? deltaY * 400 : deltaY;
  const d = Math.min(Math.max(Number.isFinite(px) ? px : 0, -240), 240);
  return Math.exp(-d * (ctrlKey ? 0.01 : 0.0016));
}

/**
 * 가운데 단어를 화면 한가운데에 둔 채, 상자(box) 전체가 들어오는 가장 큰 배율(최대 kMax).
 * 상자는 가운데 단어 기준 좌우·상하가 다를 수 있어서, 더 먼 쪽에 맞춘다 → 가운데 단어가 늘 화면 가운데에 있다.
 */
export function fitCentered(box: Box, w: number, h: number, margin = 56, kMax = 1): Camera {
  const halfW = Math.max(-box.minX, box.maxX, 1);
  const halfH = Math.max(-box.minY, box.maxY, 1);
  const k = Math.min(kMax, (w / 2 - margin) / halfW, (h / 2 - margin) / halfH);
  return centered(w, h, k);
}

/**
 * 상자가 화면(여백 margin 안쪽)에 들어오도록 가장 조금만 움직인다. 이미 들어 있으면 그대로.
 * 상자가 화면보다 크면 들어오는 배율까지 줄이고(상자의 가운데는 화면에서 제자리), 그다음 모자란 만큼만 옮긴다.
 */
export function ensureVisible(cam: Camera, box: Box, w: number, h: number, margin = 48): Camera {
  const bw = Math.max(box.maxX - box.minX, 1);
  const bh = Math.max(box.maxY - box.minY, 1);
  let { x, y, k } = cam;
  const kFit = clampK(Math.min((w - 2 * margin) / bw, (h - 2 * margin) / bh));
  if (k > kFit) {
    const cx = (box.minX + box.maxX) / 2;
    const cy = (box.minY + box.maxY) / 2;
    const sx = x + cx * k;
    const sy = y + cy * k;
    k = kFit;
    x = sx - cx * k;
    y = sy - cy * k;
  }
  const left = x + box.minX * k;
  const right = x + box.maxX * k;
  const top = y + box.minY * k;
  const bottom = y + box.maxY * k;
  if (left < margin) x += margin - left;
  else if (right > w - margin) x -= right - (w - margin);
  if (top < margin) y += margin - top;
  else if (bottom > h - margin) y -= bottom - (h - margin);
  return { x, y, k };
}

/** 현재 카메라를 목표에 가까이 당긴다(t: 0~1). 거의 닿으면 목표로 붙인다 */
export function approach(cur: Camera, target: Camera, t: number): Camera {
  const dx = target.x - cur.x;
  const dy = target.y - cur.y;
  const dk = target.k - cur.k;
  if (Math.abs(dx) < 0.1 && Math.abs(dy) < 0.1 && Math.abs(dk) < 0.0005) return { ...target };
  return { x: cur.x + dx * t, y: cur.y + dy * t, k: cur.k + dk * t };
}

export const sameCamera = (a: Camera, b: Camera) => a.x === b.x && a.y === b.y && a.k === b.k;
