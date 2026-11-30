import { approach, centered, ensureVisible, fitCentered, sameCamera, wheelFactor, zoomAt, type Camera } from "@/lib/tree-camera";
import type { Graph } from "@/lib/tree-graph";
import { Sim, hashId, rectRadius, seeded, type SimInput } from "@/lib/tree-sim";

/**
 * 트리 캔버스의 엔진: 카드 위치(물리 계산) · 카메라(확대·이동) · 둥둥 떠 있는 움직임을 매 프레임 DOM 에 직접 쓴다.
 * React 는 어떤 카드가 있는지(그래프)만 알려 주고, 위치처럼 매 프레임 바뀌는 값은 React 상태를 거치지 않는다(렌더가 프레임마다 도는 것을 피하려고).
 * 카드의 모양은 React(TreeCanvas)가 그린다. 여기서는 카드 요소를 받아서 옮기기만 한다.
 */

/** 물리 계산의 한 걸음(ms). 화면 주사율과 상관없이 같은 속도로 자리를 잡게 고정 간격으로 돌린다 */
const STEP = 1000 / 60;
/** 선이 휘는 정도(선 길이의 비율) */
const CURVE = 0.13;
/** 카드가 둥둥 뜨는 진폭(px, 세계 좌표) */
const DRIFT_MIN = 2.5;
const DRIFT_MAX = 5;
/** 선이 카드 가장자리에서 살짝 떨어지는 거리(px) */
const EDGE_INSET = 3;
/** 마우스로 누르고 움직인 거리가 이 이하면 "클릭"으로 본다(px) */
const CLICK_SLOP = 4;
/** 키보드 한 번에 움직이는 거리(px)와 확대 배율 */
const KEY_PAN = 90;
const KEY_ZOOM = 1.25;

interface Drift {
  a: number;
  b: number;
  w1: number;
  w2: number;
  p1: number;
  p2: number;
}

interface PanState {
  pointer: number;
  x: number;
  y: number;
  moved: number;
  /** 빈 곳에서 시작했는가(끝났을 때 거의 안 움직였으면 클릭으로 처리) */
  background: boolean;
}

type Ref<T> = (el: T | null) => void;

export class TreeEngine {
  private sim = new Sim();
  private graph: Graph = { nodes: [], edges: [] };

  private nodeEls = new Map<string, HTMLElement>();
  private edgeEls = new Map<string, SVGPathElement>();
  private chipEls = new Map<string, HTMLElement>();
  private refCache = new Map<string, Ref<never>>();
  private drifts = new Map<string, Drift>();
  /** 이번 프레임에 그린 카드 중심(둥둥 뜨는 움직임 포함). 선이 카드를 따라가게 한다 */
  private shown = new Map<string, { x: number; y: number }>();

  private view: HTMLElement | null = null;
  private world: HTMLElement | null = null;
  private ro: ResizeObserver | null = null;
  private off: Array<() => void> = [];

  private w = 0;
  private h = 0;
  private cam: Camera = { x: 0, y: 0, k: 1 };
  private goal: Camera = { x: 0, y: 0, k: 1 };
  private framed = false;
  private reduced = false;

  private raf = 0;
  private last = 0;
  private acc = 0;
  private sizesDirty = false;
  private needPaint = true;
  private pan: PanState | null = null;
  private onBackground: () => void = () => {};

  // ───────────── 카드 요소 등록 (React ref) ─────────────
  // React 는 렌더마다 새 ref 함수를 주면 이전 것을 null 로 불렀다가 다시 부른다. 그걸 피하려고 id 마다 같은 함수를 돌려준다.

  nodeRef(id: string): Ref<HTMLElement> {
    return this.cached(`n:${id}`, (el) => {
      const old = this.nodeEls.get(id);
      if (old === el || (!old && !el)) return;
      if (old?.firstElementChild) this.ro?.unobserve(old.firstElementChild);
      if (el) {
        this.nodeEls.set(id, el);
        if (el.firstElementChild) this.ro?.observe(el.firstElementChild); // 카드 크기(첫 자식)가 바뀌면 다시 배치
        this.needPaint = true;
      } else {
        this.nodeEls.delete(id);
        this.refCache.delete(`n:${id}`);
      }
    });
  }

  edgeRef(id: string): Ref<SVGPathElement> {
    return this.cached(`e:${id}`, (el) => {
      if (el) this.edgeEls.set(id, el);
      else {
        this.edgeEls.delete(id);
        this.refCache.delete(`e:${id}`);
      }
    });
  }

  chipRef(id: string): Ref<HTMLElement> {
    return this.cached(`c:${id}`, (el) => {
      if (el) this.chipEls.set(id, el);
      else {
        this.chipEls.delete(id);
        this.refCache.delete(`c:${id}`);
      }
    });
  }

  private cached<T>(key: string, fn: Ref<T>): Ref<T> {
    let f = this.refCache.get(key) as Ref<T> | undefined;
    if (!f) {
      f = fn;
      this.refCache.set(key, f as Ref<never>);
    }
    return f;
  }

  // ───────────── 붙이고 떼기 ─────────────

  attach(view: HTMLElement, world: HTMLElement, onBackgroundClick: () => void): void {
    this.detach();
    this.view = view;
    this.world = world;
    this.onBackground = onBackgroundClick;
    this.reduced = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.w = view.clientWidth;
    this.h = view.clientHeight;
    this.cam = this.goal = centered(this.w, this.h);
    this.framed = false;

    this.ro = new ResizeObserver((entries) => {
      for (const e of entries) {
        if (e.target === view) this.resized(view.clientWidth, view.clientHeight);
        else this.sizesDirty = true;
      }
    });
    this.ro.observe(view);
    this.nodeEls.forEach((el) => el.firstElementChild && this.ro?.observe(el.firstElementChild));

    const on = <K extends keyof HTMLElementEventMap>(type: K, fn: (e: HTMLElementEventMap[K]) => void, opts?: AddEventListenerOptions) => {
      view.addEventListener(type, fn, opts);
      this.off.push(() => view.removeEventListener(type, fn, opts));
    };
    on("wheel", this.onWheel, { passive: false }); // 페이지가 같이 스크롤·확대되지 않게 막아야 해서 passive 가 아니다
    on("pointerdown", this.onPointerDown);
    on("pointermove", this.onPointerMove);
    on("pointerup", this.onPointerUp);
    on("pointercancel", this.onPointerUp);
    on("mousedown", (e) => e.button === 1 && e.preventDefault()); // 휠 클릭의 자동 스크롤 표시를 막는다
    on("auxclick", (e) => e.button === 1 && e.preventDefault());
    on("keydown", this.onKey);
    on("focusin", this.onFocusIn);

    this.applyCamera();
    this.last = 0;
    this.raf = requestAnimationFrame(this.loop);
  }

  detach(): void {
    cancelAnimationFrame(this.raf);
    this.off.forEach((f) => f());
    this.off = [];
    this.ro?.disconnect();
    this.ro = null;
    this.pan = null;
    this.view = null;
    this.world = null;
  }

  // ───────────── 그래프 반영 ─────────────

  /** 카드 목록이 바뀔 때마다(React 가 DOM 을 갱신한 직후, 그림이 그려지기 전에) 부른다 */
  update(graph: Graph): void {
    this.graph = graph;
    const ids = new Set(graph.nodes.map((n) => n.id));
    for (const id of [...this.drifts.keys()]) if (!ids.has(id)) this.drifts.delete(id);
    for (const id of [...this.shown.keys()]) if (!ids.has(id)) this.shown.delete(id);
    for (const n of graph.nodes) {
      if (n.kind === "root" || this.drifts.has(n.id)) continue;
      const r = seeded(hashId(n.id) ^ 0x9e3779b9);
      this.drifts.set(n.id, {
        a: DRIFT_MIN + r() * (DRIFT_MAX - DRIFT_MIN),
        b: DRIFT_MIN + r() * (DRIFT_MAX - DRIFT_MIN),
        w1: 0.45 + r() * 0.55,
        w2: 0.4 + r() * 0.55,
        p1: r() * Math.PI * 2,
        p2: r() * Math.PI * 2,
      });
    }
    this.sim.sync(this.inputs());
    if (this.reduced) this.sim.settle();
    if (!this.framed && this.w > 0) this.fit(true);
    this.needPaint = true;
    this.paint(performance.now()); // 새 카드가 (0, 0) 에 한 프레임 보이지 않게 그리기 전에 제자리에 둔다
  }

  private inputs(): SimInput[] {
    return this.graph.nodes.map((n) => {
      const el = this.nodeEls.get(n.id)?.firstElementChild as HTMLElement | null | undefined;
      return {
        id: n.id,
        parent: n.parent,
        side: n.side === "head" ? 1 : n.side === "tail" ? -1 : 0,
        hw: (el?.offsetWidth || 120) / 2,
        hh: (el?.offsetHeight || 44) / 2,
        weight: n.weight,
        index: n.index,
        count: n.count,
      };
    });
  }

  // ───────────── 카메라 ─────────────

  /** 모든 카드가 보이도록 맞춘다. 가운데 단어는 화면 가운데에 둔다 (instant: 애니메이션 없이 바로) */
  fit(instant = false): void {
    if (this.w <= 0) return;
    const ghost = this.sim.clone();
    ghost.settle();
    const box = ghost.bbox();
    if (!box) return;
    this.goal = fitCentered(box, this.w, this.h);
    if (instant || !this.framed) this.cam = this.goal;
    this.framed = true;
    this.applyCamera();
    this.needPaint = true;
  }

  /** 주어진 카드들이 (다 자리 잡은 뒤) 화면에 들어오도록 가장 조금만 옮기고, 필요하면 줄인다 */
  reveal(ids: string[]): void {
    if (this.w <= 0) return;
    const ghost = this.sim.clone();
    ghost.settle();
    const box = ghost.bbox(ids);
    if (box) this.goal = ensureVisible(this.goal, box, this.w, this.h);
  }

  zoomBy(factor: number): void {
    this.goal = zoomAt(this.goal, factor, this.w / 2, this.h / 2);
  }

  private resized(w: number, h: number): void {
    if (this.w > 0) {
      // 화면 크기가 바뀌어도 보던 한가운데는 그대로
      const dx = (w - this.w) / 2;
      const dy = (h - this.h) / 2;
      this.cam = { ...this.cam, x: this.cam.x + dx, y: this.cam.y + dy };
      this.goal = { ...this.goal, x: this.goal.x + dx, y: this.goal.y + dy };
    }
    this.w = w;
    this.h = h;
    if (!this.framed && w > 0 && this.graph.nodes.length > 0) this.fit(true);
    this.applyCamera();
  }

  private applyCamera(): void {
    if (this.world) this.world.style.transform = `translate(${this.cam.x.toFixed(2)}px, ${this.cam.y.toFixed(2)}px) scale(${this.cam.k.toFixed(4)})`;
  }

  // ───────────── 프레임 ─────────────

  private loop = (now: number): void => {
    this.raf = requestAnimationFrame(this.loop);
    const dt = Math.min(now - (this.last || now), 100);
    this.last = now;

    if (this.sizesDirty) {
      this.sizesDirty = false;
      this.sim.sync(this.inputs()); // 글꼴이 늦게 적용되는 등으로 카드 폭이 달라졌을 때
    }
    let moving = false;
    if (this.sim.active) {
      moving = true;
      this.acc += dt;
      for (let n = 0; this.acc >= STEP && n < 3; n++) {
        this.sim.tick();
        this.acc -= STEP;
      }
      if (this.acc > STEP) this.acc = 0;
    }
    if (!sameCamera(this.cam, this.goal)) {
      this.cam = this.reduced ? this.goal : approach(this.cam, this.goal, 1 - Math.exp(-dt * 0.012));
      this.applyCamera();
    }
    if (this.reduced && !moving && !this.needPaint) return; // 움직임 줄이기: 떠다니지 않으니 바뀐 게 없으면 그리지 않는다
    this.paint(now);
    this.needPaint = false;
  };

  /** 카드·선·연결요소의 위치를 DOM 에 쓴다 */
  private paint(now: number): void {
    const t = now / 1000;
    const shown = this.shown;
    for (const n of this.graph.nodes) {
      const body = this.sim.peek(n.id);
      if (!body) continue;
      const d = this.reduced ? undefined : this.drifts.get(n.id);
      const x = body.x + (d ? d.a * Math.sin(t * d.w1 + d.p1) : 0);
      const y = body.y + (d ? d.b * Math.cos(t * d.w2 + d.p2) : 0);
      let s = shown.get(n.id);
      if (!s) shown.set(n.id, (s = { x, y }));
      s.x = x;
      s.y = y;
      const el = this.nodeEls.get(n.id);
      if (el) el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    }

    for (const e of this.graph.edges) {
      const path = this.edgeEls.get(e.id);
      const chip = this.chipEls.get(e.id);
      const a = shown.get(e.from);
      const b = shown.get(e.to);
      const ha = this.sim.peek(e.from);
      const hb = this.sim.peek(e.to);
      if (!a || !b || !ha || !hb) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy);
      const ux = dx / (dist || 1);
      const uy = dy / (dist || 1);
      // 선은 카드 가장자리에서 가장자리로 잇는다 — 반투명한 카드 뒤로 선이 비쳐 보이지 않게
      const ra = rectRadius(ha.hw + EDGE_INSET, ha.hh + EDGE_INSET, ux, uy);
      const rb = rectRadius(hb.hw + EDGE_INSET, hb.hh + EDGE_INSET, ux, uy);
      const len = dist - ra - rb;
      if (len < 6) {
        path?.setAttribute("d", "");
        if (chip) chip.style.visibility = "hidden";
        continue;
      }
      const x1 = a.x + ux * ra;
      const y1 = a.y + uy * ra;
      const x2 = b.x - ux * rb;
      const y2 = b.y - uy * rb;
      const bend = (hashId(e.id) & 1 ? 1 : -1) * len * CURVE;
      const cx = (x1 + x2) / 2 - uy * bend;
      const cy = (y1 + y2) / 2 + ux * bend;
      path?.setAttribute("d", `M${x1.toFixed(1)} ${y1.toFixed(1)}Q${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`);
      if (chip) {
        chip.style.visibility = "";
        chip.style.transform = `translate(${((x1 + 2 * cx + x2) / 4).toFixed(1)}px, ${((y1 + 2 * cy + y2) / 4).toFixed(1)}px)`;
      }
    }
  }

  // ───────────── 입력: 휠 = 확대·축소, 휠 클릭/빈 곳 드래그 = 이동 ─────────────

  private onWheel = (e: WheelEvent): void => {
    e.preventDefault();
    const r = this.view?.getBoundingClientRect();
    if (!r) return;
    this.goal = zoomAt(this.goal, wheelFactor(e.deltaY, e.deltaMode, e.ctrlKey), e.clientX - r.left, e.clientY - r.top);
  };

  private onPointerDown = (e: PointerEvent): void => {
    const middle = e.button === 1;
    const background = e.button === 0 && !(e.target as Element).closest("button, a, input, .tree-ctl");
    if (!middle && !background) return;
    if (middle) e.preventDefault();
    this.goal = this.cam; // 이동하던 애니메이션은 멈추고 손에 붙는다
    this.pan = { pointer: e.pointerId, x: e.clientX, y: e.clientY, moved: 0, background };
    this.view?.setPointerCapture(e.pointerId);
    this.view?.setAttribute("data-panning", "true");
  };

  private onPointerMove = (e: PointerEvent): void => {
    const p = this.pan;
    if (!p || e.pointerId !== p.pointer) return;
    const dx = e.clientX - p.x;
    const dy = e.clientY - p.y;
    p.x = e.clientX;
    p.y = e.clientY;
    p.moved += Math.abs(dx) + Math.abs(dy);
    this.cam = { ...this.cam, x: this.cam.x + dx, y: this.cam.y + dy };
    this.goal = this.cam;
    this.applyCamera();
  };

  private onPointerUp = (e: PointerEvent): void => {
    const p = this.pan;
    if (!p || e.pointerId !== p.pointer) return;
    this.pan = null;
    if (this.view?.hasPointerCapture(e.pointerId)) this.view.releasePointerCapture(e.pointerId);
    this.view?.removeAttribute("data-panning");
    if (e.type === "pointerup" && p.background && p.moved <= CLICK_SLOP) this.onBackground();
  };

  private onKey = (e: KeyboardEvent): void => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const pan = (dx: number, dy: number) => (this.goal = { ...this.goal, x: this.goal.x + dx, y: this.goal.y + dy });
    switch (e.key) {
      case "+":
      case "=":
        this.zoomBy(KEY_ZOOM);
        break;
      case "-":
      case "_":
        this.zoomBy(1 / KEY_ZOOM);
        break;
      case "0":
        this.fit();
        break;
      case "ArrowLeft":
        pan(KEY_PAN, 0);
        break;
      case "ArrowRight":
        pan(-KEY_PAN, 0);
        break;
      case "ArrowUp":
        pan(0, KEY_PAN);
        break;
      case "ArrowDown":
        pan(0, -KEY_PAN);
        break;
      default:
        return;
    }
    e.preventDefault();
  };

  /** 키보드(Tab)로 화면 밖의 카드에 포커스가 가면 그 카드가 보이게 옮긴다 */
  private onFocusIn = (e: FocusEvent): void => {
    const id = (e.target as Element).closest<HTMLElement>("[data-node]")?.dataset.node;
    const box = id ? this.sim.bbox([id]) : null;
    if (box) this.goal = ensureVisible(this.goal, box, this.w, this.h, 28);
  };
}
