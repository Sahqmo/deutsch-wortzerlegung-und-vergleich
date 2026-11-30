import { describe, expect, it } from "vitest";
import { K_MAX, K_MIN, approach, centered, clampK, ensureVisible, fitCentered, wheelFactor, zoomAt, type Box } from "./tree-camera";

const toScreen = (c: { x: number; y: number; k: number }, wx: number, wy: number) => ({ x: wx * c.k + c.x, y: wy * c.k + c.y });

describe("zoomAt", () => {
  it("커서 아래의 세계 점은 확대·축소 뒤에도 화면에서 같은 자리에 있다", () => {
    const cam = { x: 120, y: 80, k: 0.8 };
    const wx = (300 - cam.x) / cam.k;
    const wy = (200 - cam.y) / cam.k;
    for (const f of [0.5, 1.3, 2, 0.9]) {
      const z = zoomAt(cam, f, 300, 200);
      const s = toScreen(z, wx, wy);
      expect(s.x).toBeCloseTo(300, 6);
      expect(s.y).toBeCloseTo(200, 6);
    }
  });

  it("배율은 K_MIN~K_MAX 안에 머문다 (한계에서도 점이 안 밀린다)", () => {
    const cam = { x: 400, y: 300, k: 1 };
    expect(zoomAt(cam, 1000, 10, 10).k).toBe(K_MAX);
    expect(zoomAt(cam, 0.0001, 10, 10).k).toBe(K_MIN);
    const atMax = { x: 50, y: 60, k: K_MAX };
    expect(zoomAt(atMax, 2, 100, 100)).toEqual(atMax);
  });

  it("이상한 배율(NaN, 0, 음수)은 무시한다", () => {
    const cam = { x: 5, y: 6, k: 1 };
    expect(zoomAt(cam, NaN, 0, 0)).toEqual(cam);
    expect(zoomAt(cam, 0, 0, 0)).toEqual(cam);
    expect(zoomAt(cam, -2, 0, 0)).toEqual(cam);
    expect(clampK(NaN)).toBe(1);
  });
});

describe("wheelFactor", () => {
  it("위로 굴리면 확대(>1), 아래로 굴리면 축소(<1), 마우스 휠 한 칸은 약 15%", () => {
    expect(wheelFactor(-100, 0, false)).toBeGreaterThan(1);
    expect(wheelFactor(100, 0, false)).toBeLessThan(1);
    expect(wheelFactor(-100, 0, false)).toBeCloseTo(1.17, 1);
    expect(wheelFactor(0, 0, false)).toBe(1);
  });

  it("한 번에 너무 크게 변하지 않고, 줄 단위(deltaMode 1)·핀치(ctrlKey)도 반영한다", () => {
    expect(wheelFactor(-100000, 0, false)).toBeCloseTo(Math.exp(240 * 0.0016), 6);
    expect(wheelFactor(-3, 1, false)).toBeCloseTo(wheelFactor(-48, 0, false), 6);
    expect(wheelFactor(-5, 0, true)).toBeGreaterThan(wheelFactor(-5, 0, false));
    expect(wheelFactor(NaN, 0, false)).toBe(1);
  });
});

describe("fitCentered", () => {
  it("가운데 단어를 화면 한가운데에 둔다", () => {
    const cam = fitCentered({ minX: -300, maxX: 200, minY: -100, maxY: 100 }, 1000, 600);
    expect(cam.x).toBe(500);
    expect(cam.y).toBe(300);
  });

  it("더 먼 쪽이 화면 안(여백 포함)에 들어오는 배율이고, 작은 트리는 1 이상으로 확대하지 않는다", () => {
    const box: Box = { minX: -1500, maxX: 600, minY: -400, maxY: 380 };
    const cam = fitCentered(box, 1000, 600, 56);
    expect(cam.k).toBeCloseTo((500 - 56) / 1500, 6);
    const left = cam.x + box.minX * cam.k;
    expect(left).toBeGreaterThanOrEqual(56 - 1e-6);
    expect(fitCentered({ minX: -50, maxX: 50, minY: -20, maxY: 20 }, 1000, 600).k).toBe(1);
  });

  it("세로가 더 길면 세로에 맞춘다", () => {
    const cam = fitCentered({ minX: -100, maxX: 100, minY: -900, maxY: 900 }, 1000, 600, 50);
    expect(cam.k).toBeCloseTo((300 - 50) / 900, 6);
  });
});

describe("ensureVisible", () => {
  const cam = centered(1000, 600);

  it("이미 들어 있으면 그대로", () => {
    expect(ensureVisible(cam, { minX: -200, maxX: 300, minY: -100, maxY: 150 }, 1000, 600)).toEqual(cam);
  });

  it("벗어난 만큼만 옮긴다 (여백 48px 안쪽으로)", () => {
    const out = ensureVisible(cam, { minX: 100, maxX: 700, minY: -50, maxY: 50 }, 1000, 600, 48);
    expect(out.k).toBe(1);
    expect(out.x + 700 * out.k).toBeCloseTo(1000 - 48, 6);
    expect(out.y).toBe(cam.y);
    const up = ensureVisible(cam, { minX: 0, maxX: 100, minY: -600, maxY: -200 }, 1000, 600, 48);
    expect(up.y + -600 * up.k).toBeCloseTo(48, 6);
  });

  it("화면보다 큰 상자는 들어오도록 배율을 줄인다", () => {
    const box: Box = { minX: -100, maxX: 1500, minY: -100, maxY: 100 };
    const out = ensureVisible(cam, box, 1000, 600, 48);
    expect(out.k).toBeCloseTo((1000 - 96) / 1600, 6);
    expect(out.x + box.minX * out.k).toBeGreaterThanOrEqual(48 - 1e-6);
    expect(out.x + box.maxX * out.k).toBeLessThanOrEqual(1000 - 48 + 1e-6);
  });
});

describe("approach", () => {
  it("목표에 가까워지다가 거의 닿으면 목표로 붙는다", () => {
    const target = { x: 100, y: -40, k: 1.5 };
    let c = { x: 0, y: 0, k: 1 };
    for (let i = 0; i < 80; i++) c = approach(c, target, 0.25);
    expect(c).toEqual(target);
    const mid = approach({ x: 0, y: 0, k: 1 }, target, 0.5);
    expect(mid).toEqual({ x: 50, y: -20, k: 1.25 });
  });
});
