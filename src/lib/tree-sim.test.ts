import { describe, expect, it } from "vitest";
import { SIM, Sim, hashId, rectRadius, seeded, type SimInput } from "./tree-sim";

const ROOT_IN: SimInput = { id: "root", parent: null, side: 0, hw: 70, hh: 26, weight: 1, index: 0, count: 1 };

/** 오른쪽 가지 n개, 왼쪽 가지 m개, 첫 가지마다 손자 g개 */
function sample(n: number, m: number, g = 0): SimInput[] {
  const out: SimInput[] = [ROOT_IN];
  const add = (side: 1 | -1, count: number) => {
    for (let i = 0; i < count; i++) {
      const id = `${side > 0 ? "head" : "tail"}:w${i}`;
      const w = 1 - i / Math.max(count, 1);
      out.push({ id, parent: "root", side, hw: 40 + (i % 4) * 14, hh: 20, weight: w, index: i, count });
      if (i < 3) {
        for (let j = 0; j < g; j++) out.push({ id: `${id}/c${j}`, parent: id, side, hw: 36 + (j % 3) * 10, hh: 18, weight: 1 - j / g, index: j, count: g });
      }
    }
  };
  add(1, n);
  add(-1, m);
  return out;
}

const overlaps = (sim: Sim, ids: string[], tol = 1) => {
  const found: string[] = [];
  for (let i = 0; i < ids.length; i++) {
    for (let j = i + 1; j < ids.length; j++) {
      const a = sim.position(ids[i])!;
      const b = sim.position(ids[j])!;
      const ha = sim.half(ids[i])!;
      const hb = sim.half(ids[j])!;
      if (Math.abs(a.x - b.x) < ha.hw + hb.hw - tol && Math.abs(a.y - b.y) < ha.hh + hb.hh - tol) found.push(`${ids[i]} ~ ${ids[j]}`);
    }
  }
  return found;
};

describe("hashId · seeded", () => {
  it("같은 입력이면 같은 값, 다른 입력이면 (거의 항상) 다른 값", () => {
    expect(hashId("head:schirm")).toBe(hashId("head:schirm"));
    expect(hashId("head:schirm")).not.toBe(hashId("tail:schirm"));
    const a = seeded(7);
    const b = seeded(7);
    expect([a(), a(), a()]).toEqual([b(), b(), b()]);
    for (let i = 0; i < 50; i++) {
      const v = a();
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThan(1);
    }
  });
});

describe("rectRadius", () => {
  it("방향에 따라 사각형 가장자리까지의 거리가 다르다", () => {
    expect(rectRadius(50, 20, 1, 0)).toBe(50);
    expect(rectRadius(50, 20, 0, 1)).toBe(20);
    expect(rectRadius(50, 20, Math.SQRT1_2, Math.SQRT1_2)).toBeCloseTo(20 * Math.SQRT2, 6);
  });
});

describe("Sim", () => {
  it("다 자리 잡으면 카드끼리 겹치지 않는다 (오른쪽 12 · 왼쪽 7 · 손자 포함)", () => {
    const inputs = sample(12, 7, 6);
    const sim = new Sim();
    sim.sync(inputs);
    sim.settle();
    expect(sim.active).toBe(false);
    expect(overlaps(sim, inputs.map((i) => i.id))).toEqual([]);
  });

  it("카드 수가 많아도(오른쪽 40) 겹치지 않고 모든 좌표가 유한하다", () => {
    const inputs = sample(40, 3, 4);
    const sim = new Sim();
    sim.sync(inputs);
    sim.settle();
    for (const i of inputs) {
      const p = sim.position(i.id)!;
      expect(Number.isFinite(p.x) && Number.isFinite(p.y)).toBe(true);
    }
    expect(overlaps(sim, inputs.map((i) => i.id))).toEqual([]);
  });

  it("가운데 단어는 움직이지 않고, 오른쪽 가지는 오른쪽·왼쪽 가지는 왼쪽에 머문다", () => {
    const inputs = sample(10, 10, 5);
    const sim = new Sim();
    sim.sync(inputs);
    sim.settle();
    expect(sim.position("root")).toEqual({ x: 0, y: 0 });
    for (const i of inputs) {
      if (i.side === 0) continue;
      const p = sim.position(i.id)!;
      expect(p.x * i.side).toBeGreaterThan(ROOT_IN.hw + i.hw);
    }
  });

  it("같은 입력이면 항상 같은 배치다", () => {
    const run = () => {
      const s = new Sim();
      s.sync(sample(9, 5, 4));
      s.settle();
      return sample(9, 5, 4).map((i) => s.position(i.id));
    };
    expect(run()).toEqual(run());
  });

  it("자주 쓰는 말(weight 큼)이 드문 말보다 부모에 가깝다", () => {
    const sim = new Sim();
    sim.sync([
      ROOT_IN,
      { id: "head:a", parent: "root", side: 1, hw: 50, hh: 20, weight: 1, index: 0, count: 2 },
      { id: "head:b", parent: "root", side: 1, hw: 50, hh: 20, weight: 0, index: 1, count: 2 },
    ]);
    sim.settle();
    const a = sim.position("head:a")!;
    const b = sim.position("head:b")!;
    expect(Math.hypot(a.x, a.y)).toBeLessThan(Math.hypot(b.x, b.y));
  });

  it("카드를 더하면 다시 데워지고, 이미 있던 카드는 크게 튀지 않는다", () => {
    const base = sample(6, 0, 0);
    const sim = new Sim();
    sim.sync(base);
    sim.settle();
    const before = base.map((i) => sim.position(i.id)!);
    expect(sim.active).toBe(false);

    sim.sync([...base, { id: "head:w0/x", parent: "head:w0", side: 1, hw: 40, hh: 18, weight: 0.5, index: 0, count: 1 }]);
    expect(sim.active).toBe(true);
    sim.settle();
    base.forEach((i, k) => {
      const p = sim.position(i.id)!;
      expect(Math.hypot(p.x - before[k].x, p.y - before[k].y)).toBeLessThan(260);
    });
    expect(sim.has("head:w0/x")).toBe(true);
  });

  it("같은 입력으로 다시 sync 해도 데워지지 않는다. 카드를 빼면 그 카드는 사라진다", () => {
    const inputs = sample(5, 5, 2);
    const sim = new Sim();
    sim.sync(inputs);
    sim.settle();
    sim.sync(inputs);
    expect(sim.active).toBe(false);
    sim.sync(inputs.filter((i) => !i.id.startsWith("head:w0")));
    expect(sim.has("head:w0")).toBe(false);
    expect(sim.has("head:w0/c0")).toBe(false);
    expect(sim.has("head:w1")).toBe(true);
  });

  it("clone 은 독립이고, 끝까지 돌린 clone 의 결과가 본체를 같은 걸음수만큼 돌린 결과와 같다", () => {
    const sim = new Sim();
    sim.sync(sample(8, 4, 3));
    const ghost = sim.clone();
    const steps = ghost.settle();
    expect(sim.alpha).toBeGreaterThan(SIM.ALPHA_MIN);
    for (let i = 0; i < steps; i++) sim.tick();
    for (const i of sample(8, 4, 3)) expect(sim.position(i.id)).toEqual(ghost.position(i.id));
  });

  it("bbox 는 카드 크기까지 포함한다", () => {
    const sim = new Sim();
    sim.sync([ROOT_IN]);
    expect(sim.bbox()).toEqual({ minX: -70, maxX: 70, minY: -26, maxY: 26 });
    expect(new Sim().bbox()).toBeNull();
    expect(sim.bbox(["nope"])).toBeNull();
  });
});
