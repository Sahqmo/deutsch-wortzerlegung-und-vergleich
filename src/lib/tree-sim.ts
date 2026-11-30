import type { Box } from "./tree-camera";

/**
 * 가지치기 트리 캔버스의 배치: 카드들을 힘으로 밀고 당겨 자리를 잡는 작은 물리 계산(DOM과 분리, 테스트 대상).
 * 세계 좌표의 원점(0, 0)은 가운데 단어이고 움직이지 않는다. 오른쪽(side 1)은 앞에 오는 합성어, 왼쪽(side -1)은 뒤에 오는 합성어.
 *
 * - 부모-자식은 스프링으로 이어진다. 길이는 두 카드의 가장자리 사이가 일정하게 벌어지는 정도이고, 드문 말일수록 조금 더 멀다.
 * - 카드끼리는 서로 밀어낸다(멀리서는 부드럽게, 겹치면 사각형끼리 확실히 떼어낸다).
 * - 가지는 부모가 뻗은 바깥쪽으로 조금씩 밀리고, 가운데 단어의 반대편으로는 넘어가지 못한다.
 * - 카드를 더할 때(가지를 펼치거나 더 불러올 때) 이미 자리 잡은 카드는 그 자리에 고정된다. 고정된 카드는 끌려오지 않고
 *   새 카드와 부딪힐 때만 밀려나므로, 펼칠수록 배치는 넓어지기만 하고 서로 좁아지지 않는다.
 * 같은 입력이면 항상 같은 배치가 나오도록 무작위는 카드 id 로 만든 고정 값만 쓴다.
 */

export interface SimInput {
  id: string;
  /** 부모 id. null 이면 가운데 단어(고정) */
  parent: string | null;
  side: -1 | 0 | 1;
  /** 카드 크기의 절반(px) */
  hw: number;
  hh: number;
  /** 0~1. 클수록(자주 쓰는 말) 부모에 가깝게 놓인다 */
  weight: number;
  /** 같은 부모 아래 형제 중 몇 번째인가 / 형제 수. 처음 놓을 때 부채꼴로 펼치는 데 쓴다 */
  index: number;
  count: number;
}

interface Body extends SimInput {
  /** -1~1, 카드 id 로 정해지는 고정 값(간격 들쭉날쭉) */
  jit: number;
  /** 이미 자리 잡은 카드: 힘(스프링·당김·밀어냄)을 받지 않고, 다른 카드와 겹칠 때만 밀려난다 */
  pinned: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
}

export const SIM = {
  /** 부모와 자식 카드 가장자리 사이의 목표 간격(px) */
  GAP: 110,
  /** 드문 말(weight 0)은 간격이 이만큼 비율로 더 벌어진다 */
  RARE_STRETCH: 1.0,
  /** 부모와의 간격이 카드마다 이만큼(비율) 안팎으로 들쭉날쭉해서 줄 맞춘 열처럼 보이지 않게 한다 */
  JITTER: 0.32,
  /** 가운데 단어가 아닌 카드에서 뻗는 가지(2단계 이후)의 간격은 이 비율로 줄인다 */
  DEEP_SCALE: 0.72,
  /** 카드 사이에 최소로 남기는 틈(px) */
  PAD: 16,
  /** 가운데 카드와 첫 가지 사이의 최소 틈(px) */
  CENTER_GAP: 40,
  /** 처음 놓을 때 부모 가장자리에서 떨어뜨리는 거리(px) */
  SPAWN: 26,
  K_LINK: 0.14,
  K_OUT: 1.1,
  K_CHARGE: 1700,
  CHARGE_RANGE: 560,
  K_GRAV: 0.08,
  FRICTION: 0.6,
  COLLIDE: 0.85,
  ALPHA_DECAY: 0.03,
  ALPHA_MIN: 0.003,
  HEAT_NEW: 0.85,
  HEAT_SIZE: 0.4,
  HEAT_REMOVE: 0.3,
  /** 식은 뒤에도 겹침이 남아 있으면 분리만 이어서 하는 최대 걸음 수 */
  SETTLE_EXTRA: 160,
  /** 식은 뒤 한 걸음에 겹침을 푸는 횟수 */
  COOL_PASSES: 6,
  /** 이만큼(px) 넘게 겹쳐 있어야 "아직 겹침"으로 본다 */
  OVERLAP_TOL: 1,
  /** 겹침을 풀 때 새 카드가 고정된 카드보다 이 배만큼 더 비켜난다(이미 있던 배치를 덜 흔들려고) */
  NEW_YIELD: 3,
} as const;

/** 문자열 → 32비트 정수 (FNV-1a) */
export function hashId(id: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < id.length; i++) {
    h ^= id.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** 시드가 같으면 같은 수열을 내는 난수 (mulberry32) */
export function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** 사각형(반폭 hw, 반높이 hh)의 중심에서 방향 (ux, uy) 로 가장자리까지의 거리 */
export function rectRadius(hw: number, hh: number, ux: number, uy: number): number {
  const ax = Math.abs(ux);
  const ay = Math.abs(uy);
  const tx = ax > 1e-6 ? hw / ax : Infinity;
  const ty = ay > 1e-6 ? hh / ay : Infinity;
  return Math.min(tx, ty);
}

export class Sim {
  private map = new Map<string, Body>();
  private list: Body[] = [];
  private root: Body | null = null;
  alpha = 0;
  /** 식은 뒤에도 겹침이 남아 분리를 이어가야 하는가 / 그렇게 이어간 걸음 수 */
  private crowded = false;
  private extra = 0;

  /** 아직 움직이는 중인가: 열이 남았거나, 식었어도 겹친 카드가 남아 있다 */
  get active() {
    return this.alpha > SIM.ALPHA_MIN || this.crowded;
  }

  get size() {
    return this.map.size;
  }

  has(id: string) {
    return this.map.has(id);
  }

  position(id: string): { x: number; y: number } | undefined {
    const b = this.map.get(id);
    return b && { x: b.x, y: b.y };
  }

  /** 위치와 크기를 복사 없이 들여다본다(매 프레임 쓰는 곳용). 읽기만 할 것 */
  peek(id: string): Readonly<{ x: number; y: number; hw: number; hh: number }> | undefined {
    return this.map.get(id);
  }

  /** id 의 카드 크기의 절반 */
  half(id: string): { hw: number; hh: number } | undefined {
    const b = this.map.get(id);
    return b && { hw: b.hw, hh: b.hh };
  }

  /**
   * 카드 목록을 맞춘다. 부모가 자식보다 앞에 오게 줄 세워서 넘긴다(새 카드를 부모 곁에 놓으려고).
   * 새로 생기거나 사라지거나 크기가 변하면 다시 데워서 주변 카드가 자리를 새로 잡는다.
   */
  sync(inputs: SimInput[]): void {
    const ids = new Set(inputs.map((i) => i.id));
    let heat = 0;
    // 새 카드가 생기면 그 전부터 있던 카드는 지금 자리에 고정한다 → 새 가지에 끌려 기존 카드끼리 좁아지지 않는다
    if (inputs.some((i) => !this.map.has(i.id))) {
      for (const b of this.map.values()) {
        b.pinned = true;
        b.vx = 0;
        b.vy = 0;
      }
    }
    for (const id of [...this.map.keys()]) {
      if (!ids.has(id)) {
        this.map.delete(id);
        heat = Math.max(heat, SIM.HEAT_REMOVE);
      }
    }
    for (const inp of inputs) {
      const b = this.map.get(inp.id);
      if (b) {
        if (Math.abs(b.hw - inp.hw) > 2 || Math.abs(b.hh - inp.hh) > 2) heat = Math.max(heat, SIM.HEAT_SIZE);
        Object.assign(b, inp);
      } else {
        this.map.set(inp.id, this.spawn(inp));
        heat = Math.max(heat, SIM.HEAT_NEW);
      }
    }
    this.list = [...this.map.values()];
    this.root = this.list.find((b) => b.parent === null) ?? null;
    if (heat > this.alpha) this.alpha = heat;
    if (heat > 0) this.extra = 0;
  }

  /** 새 카드: 부모가 뻗은 바깥쪽으로 부채꼴을 그리며 부모 곁에서 시작한다 */
  private spawn(inp: SimInput): Body {
    const rnd = seeded(hashId(inp.id));
    const jit = rnd() * 2 - 1;
    if (inp.parent === null) return { ...inp, jit, pinned: false, x: 0, y: 0, vx: 0, vy: 0 };
    const side = inp.side || 1;
    const p = this.map.get(inp.parent);
    if (!p) return { ...inp, jit, pinned: false, x: side * 220, y: (rnd() - 0.5) * 120, vx: 0, vy: 0 };
    const [ox, oy] = this.outward(p, side);
    const step = Math.min(0.42, 2.4 / Math.max(inp.count, 1));
    // 가장 흔한 말(index 0)이 바깥 방향의 한가운데, 그다음부터는 위·아래로 번갈아 퍼진다
    const slot = inp.index === 0 ? 0 : inp.index % 2 === 1 ? (inp.index + 1) / 2 : -inp.index / 2;
    const ang = slot * step + (rnd() - 0.5) * 0.15;
    const c = Math.cos(ang);
    const s = Math.sin(ang);
    const dist = p.hw + inp.hw + SIM.SPAWN + rnd() * 10;
    return { ...inp, jit, pinned: false, x: p.x + (ox * c - oy * s) * dist, y: p.y + (ox * s + oy * c) * dist, vx: 0, vy: 0 };
  }

  /** 부모 p 에서 자식들이 뻗어 나갈 바깥 방향(단위 벡터): 조부모→부모 방향. 부모가 가운데 단어의 바로 옆이면 좌/우 */
  private outward(p: Body, side: number): [number, number] {
    const gp = p.parent === null ? null : this.map.get(p.parent);
    if (gp) {
      const dx = p.x - gp.x;
      const dy = p.y - gp.y;
      const d = Math.hypot(dx, dy);
      if (d > 1) return [dx / d, dy / d];
    }
    return [side, 0];
  }

  /** 한 걸음. 열이 남았으면 힘을 쓰고, 식은 뒤(겹침만 풀어 주는 단계)에는 분리만 한다 */
  tick(): void {
    const hot = this.alpha > SIM.ALPHA_MIN;
    if (hot) this.applyForces();
    // 식은 뒤에는 힘이 없으니 겹침 풀기에 집중해서 한 걸음에 여러 번 민다
    let overlapped = false;
    for (let pass = hot ? 1 : SIM.COOL_PASSES; pass > 0; pass--) {
      overlapped = this.separate();
      this.keepSides();
      if (!overlapped) break;
    }
    this.alpha += -this.alpha * SIM.ALPHA_DECAY;
    // 열은 식었는데 겹침이 남았으면 분리만 더 이어간다(끝없이 맴돌지 않게 걸음 수 제한)
    if (this.alpha <= SIM.ALPHA_MIN) {
      this.crowded = overlapped && this.extra++ < SIM.SETTLE_EXTRA;
    } else {
      this.crowded = false;
    }
  }

  private applyForces(): void {
    const a = this.alpha;
    const list = this.list;
    const n = list.length;

    // 부모-자식 스프링 + 바깥쪽으로 미는 힘
    for (const b of list) {
      if (b.parent === null || b.pinned) continue;
      const p = this.map.get(b.parent);
      if (!p) continue;
      let dx = b.x - p.x;
      let dy = b.y - p.y;
      let d = Math.hypot(dx, dy);
      if (d < 0.01) {
        dx = b.side || 1;
        dy = 0;
        d = 1;
      }
      const ux = dx / d;
      const uy = dy / d;
      const gap = SIM.GAP * (p.parent === null ? 1 : SIM.DEEP_SCALE) * (1 + SIM.RARE_STRETCH * (1 - b.weight)) * (1 + SIM.JITTER * b.jit);
      const len = rectRadius(p.hw, p.hh, ux, uy) + rectRadius(b.hw, b.hh, ux, uy) + gap;
      const f = (d - len) * SIM.K_LINK * a;
      // 가운데 단어와 고정된 카드는 안 움직이고, 그 밖의 부모는 자식에게 조금 끌려온다
      const share = p.parent === null || p.pinned ? 0 : 0.3;
      b.vx -= ux * f * (1 - share);
      b.vy -= uy * f * (1 - share);
      if (share) {
        p.vx += ux * f * share;
        p.vy += uy * f * share;
      }
      const [ox, oy] = this.outward(p, b.side);
      b.vx += ox * SIM.K_OUT * a;
      b.vy += oy * SIM.K_OUT * a;
    }

    // 카드끼리 멀리서 밀어냄
    const r2 = SIM.CHARGE_RANGE * SIM.CHARGE_RANGE;
    for (let i = 0; i < n; i++) {
      const bi = list[i];
      for (let j = i + 1; j < n; j++) {
        const bj = list[j];
        const dx = bj.x - bi.x;
        const dy = bj.y - bi.y;
        const d2 = dx * dx + dy * dy;
        if (d2 > r2) continue;
        const d = Math.max(Math.sqrt(d2), 24);
        const f = (SIM.K_CHARGE * a) / d / d;
        const fx = (dx / d) * f;
        const fy = (dy / d) * f;
        if (bi.parent !== null && !bi.pinned) {
          bi.vx -= fx;
          bi.vy -= fy;
        }
        if (bj.parent !== null && !bj.pinned) {
          bj.vx += fx;
          bj.vy += fy;
        }
      }
    }

    // 가운데 높이로 살짝 모음 + 이동. 모으는 힘은 가운데 단어에 바로 붙은 첫 가지에만 준다
    // (더 깊은 가지까지 가운데 높이로 끌어당기면 펼친 가지가 가운데로 몰려 다른 카드들을 비집고 들어간다)
    for (const b of list) {
      if (b.parent === null || b.pinned) continue;
      if (b.parent === this.root?.id) b.vy -= b.y * SIM.K_GRAV * a;
      b.vx *= SIM.FRICTION;
      b.vy *= SIM.FRICTION;
      b.x += b.vx;
      b.y += b.vy;
    }
  }

  /** 겹친 카드를 겹침이 적은 쪽 축으로 밀어 떼어낸다. 아직 눈에 띄게 겹친 쌍이 있었으면 true */
  private separate(): boolean {
    let overlapped = false;
    const list = this.list;
    const n = list.length;
    for (let i = 0; i < n; i++) {
      const bi = list[i];
      for (let j = i + 1; j < n; j++) {
        const bj = list[j];
        const dx = bj.x - bi.x;
        const dy = bj.y - bi.y;
        const ox = bi.hw + bj.hw + SIM.PAD - Math.abs(dx);
        if (ox <= 0) continue;
        const oy = bi.hh + bj.hh + SIM.PAD - Math.abs(dy);
        if (oy <= 0) continue;
        if (Math.min(ox, oy) > SIM.OVERLAP_TOL) overlapped = true;
        // 비켜나는 몫: 가운데 단어는 0, 고정된 카드는 1, 새 카드는 NEW_YIELD
        const mi = bi.parent === null ? 0 : bi.pinned ? 1 : SIM.NEW_YIELD;
        const mj = bj.parent === null ? 0 : bj.pinned ? 1 : SIM.NEW_YIELD;
        const wi = mi / (mi + mj || 1);
        const wj = mj / (mi + mj || 1);
        if (ox < oy) {
          const dir = dx === 0 ? (hashId(bi.id) & 1 ? 1 : -1) : Math.sign(dx);
          bi.x -= dir * ox * SIM.COLLIDE * wi;
          bj.x += dir * ox * SIM.COLLIDE * wj;
        } else {
          const dir = dy === 0 ? (hashId(bj.id) & 1 ? 1 : -1) : Math.sign(dy);
          bi.y -= dir * oy * SIM.COLLIDE * wi;
          bj.y += dir * oy * SIM.COLLIDE * wj;
        }
      }
    }
    return overlapped;
  }

  /** 오른쪽 가지는 가운데 단어의 오른쪽에, 왼쪽 가지는 왼쪽에 머문다 */
  private keepSides(): void {
    const root = this.root;
    const rootHw = root ? root.hw : 0;
    for (const b of this.list) {
      if (b.side === 0) continue;
      const min = rootHw + b.hw + SIM.CENTER_GAP;
      if (b.x * b.side < min) {
        b.x = b.side * min;
        b.vx = 0;
      }
    }
  }

  /** 식을 때까지(또는 maxTicks 번) 계속한다. 돌린 횟수를 돌려준다 */
  settle(maxTicks = 600): number {
    let n = 0;
    while (this.active && n < maxTicks) {
      this.tick();
      n++;
    }
    return n;
  }

  /** 지금 상태 그대로의 복사본. 복사본을 끝까지 돌려 "다 자리 잡은 모습"을 미리 계산하는 데 쓴다 */
  clone(): Sim {
    const s = new Sim();
    for (const [id, b] of this.map) s.map.set(id, { ...b });
    s.list = [...s.map.values()];
    s.root = s.list.find((b) => b.parent === null) ?? null;
    s.alpha = this.alpha;
    s.crowded = this.crowded;
    s.extra = this.extra;
    return s;
  }

  /** ids 의 카드(없으면 전부)를 감싸는 사각형. 카드가 없으면 null */
  bbox(ids?: Iterable<string>): Box | null {
    const bodies = ids ? [...ids].map((id) => this.map.get(id)).filter((b): b is Body => !!b) : this.list;
    if (bodies.length === 0) return null;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const b of bodies) {
      minX = Math.min(minX, b.x - b.hw);
      maxX = Math.max(maxX, b.x + b.hw);
      minY = Math.min(minY, b.y - b.hh);
      maxY = Math.max(maxY, b.y + b.hh);
    }
    return { minX, minY, maxX, maxY };
  }
}
