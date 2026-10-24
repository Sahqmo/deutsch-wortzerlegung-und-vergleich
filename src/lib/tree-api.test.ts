import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GET as branchesRoute } from "../app/api/tree/branches/route";
import { GET as healthRoute } from "../app/api/tree/health/route";
import { GET as treeRoute } from "../app/api/tree/route";
import { branch, list, treeResponse } from "./tree-fixtures";

const BASE = process.env.TREE_URL ?? "http://127.0.0.1:8001";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const get = (path: string) => new Request(`http://localhost${path}`);

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const calledUrl = () => new URL(String(fetchMock.mock.calls[0][0]));

describe("GET /api/tree", () => {
  it("서비스의 /tree 에 정규화한 값으로 묻고 응답을 그대로 돌려준다", async () => {
    fetchMock.mockResolvedValue(json(treeResponse()));
    const res = await treeRoute(get("/api/tree?word=%20regenschirm&limit=10&noun=false&minZipf=2.5"));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual(treeResponse());
    const url = calledUrl();
    expect(url.origin + url.pathname).toBe(`${BASE}/tree`);
    expect(Object.fromEntries(url.searchParams)).toEqual({ word: "regenschirm", limit: "10", noun: "false", min_zipf: "2.5" }); // minZipf → min_zipf
  });

  it("옵션을 안 주면 기본값을 서비스에 보낸다", async () => {
    fetchMock.mockResolvedValue(json(treeResponse()));
    await treeRoute(get("/api/tree?word=Regen"));
    expect(Object.fromEntries(calledUrl().searchParams)).toEqual({ word: "Regen", limit: "30", noun: "true", min_zipf: "0" });
  });

  it("글자가 아닌 입력은 서비스에 묻지 않고 400", async () => {
    for (const q of ["", "?word=Regen%20Schirm", "?word=Regen1", "?word=a", "?word=Regen&limit=500"]) {
      const res = await treeRoute(get(`/api/tree${q}`));
      expect(res.status, q).toBe(400);
      expect((await res.json()).reason).toBe("input");
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("서비스가 입력을 거절하면(422) 그 문장을 400 으로 전한다", async () => {
    fetchMock.mockResolvedValue(json({ detail: "서비스가 말하는 이유" }, 422));
    const res = await treeRoute(get("/api/tree?word=Regen"));
    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({ error: "서비스가 말하는 이유", reason: "input" });
  });

  it("서비스가 꺼져 있으면 503 으로 실행 방법을 알려 준다", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    const res = await treeRoute(get("/api/tree?word=Regen"));
    expect(res.status).toBe(503);
    const body = await res.json();
    expect(body.reason).toBe("unavailable");
    expect(body.error).toContain("run-tree.bat");
  });

  it("인덱스가 없다고 서비스가 알려 오면(503) 그 안내를 전한다", async () => {
    fetchMock.mockResolvedValue(json({ detail: "트리 인덱스가 없어요. build_index.py 로 먼저 만들어 주세요." }, 503));
    const res = await treeRoute(get("/api/tree?word=Regen"));
    expect(res.status).toBe(503);
    expect(await res.json()).toEqual({ error: "트리 인덱스가 없어요. build_index.py 로 먼저 만들어 주세요.", reason: "no-index" });
  });

  it("서비스 내부 오류는 502", async () => {
    fetchMock.mockResolvedValue(new Response("boom", { status: 500 }));
    const res = await treeRoute(get("/api/tree?word=Regen"));
    expect(res.status).toBe(502);
    expect((await res.json()).reason).toBe("failed");
  });

  it("스키마에 안 맞는 응답은 화면에 넘기지 않고 502", async () => {
    fetchMock.mockResolvedValue(json(treeResponse({ links: [] }))); // 요소 둘인데 경계가 없다
    const res = await treeRoute(get("/api/tree?word=Regen"));
    expect(res.status).toBe(502);
    expect((await res.json()).error).toContain("형식");
    fetchMock.mockResolvedValue(new Response("<html>", { status: 200 }));
    expect((await treeRoute(get("/api/tree?word=Regen"))).status).toBe(502);
  });
});

describe("GET /api/tree/branches", () => {
  const body = { key: "regen", side: "head", ...list([branch()], { total: 66 }) };

  it("key·side·offset 을 서비스의 /branches 로 넘긴다", async () => {
    fetchMock.mockResolvedValue(json(body));
    const res = await branchesRoute(get("/api/tree/branches?key=Regen&side=head&offset=30&limit=30&minZipf=1"));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual(body);
    const url = calledUrl();
    expect(url.pathname).toBe("/branches");
    expect(Object.fromEntries(url.searchParams)).toEqual({ key: "Regen", side: "head", offset: "30", limit: "30", noun: "true", min_zipf: "1" });
  });

  it("also 가 있으면 서비스로 쉼표로 이어서 넘긴다", async () => {
    fetchMock.mockResolvedValue(json(body));
    await branchesRoute(get("/api/tree/branches?key=kind&side=tail&also=kinder,kindes"));
    expect(Object.fromEntries(calledUrl().searchParams)).toMatchObject({ key: "kind", side: "tail", also: "kinder,kindes" });
  });

  it("also 가 없으면 서비스 쿼리에도 넣지 않는다", async () => {
    fetchMock.mockResolvedValue(json(body));
    await branchesRoute(get("/api/tree/branches?key=regen&side=head"));
    expect(calledUrl().searchParams.has("also")).toBe(false);
  });

  it("side 가 잘못되면 400", async () => {
    const res = await branchesRoute(get("/api/tree/branches?key=regen&side=left"));
    expect(res.status).toBe(400);
    expect((await res.json()).error).toContain("side");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("응답의 side 가 요청과 같은 모양인지만 검증한다 (모르는 side 는 거절)", async () => {
    fetchMock.mockResolvedValue(json({ ...body, side: "up" }));
    expect((await branchesRoute(get("/api/tree/branches?key=regen&side=head"))).status).toBe(502);
  });

  it("서비스가 꺼져 있으면 503", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    expect((await branchesRoute(get("/api/tree/branches?key=regen&side=tail"))).status).toBe(503);
  });
});

describe("GET /api/tree/health", () => {
  it("서비스와 인덱스 상태를 알려 준다", async () => {
    fetchMock.mockResolvedValue(json({ ok: true, index: true, nodes: 150899, edges: 306514, builtAt: "x" }));
    expect(await (await healthRoute()).json()).toEqual({ alive: true, index: true });
    fetchMock.mockResolvedValue(json({ ok: true, index: false }));
    expect(await (await healthRoute()).json()).toEqual({ alive: true, index: false });
  });

  it("꺼져 있거나 이상한 응답이면 alive:false", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    expect(await (await healthRoute()).json()).toEqual({ alive: false, index: false });
    fetchMock.mockResolvedValue(new Response("nope", { status: 500 }));
    expect(await (await healthRoute()).json()).toEqual({ alive: false, index: false });
    fetchMock.mockResolvedValue(json({ unexpected: true }));
    expect(await (await healthRoute()).json()).toEqual({ alive: false, index: false });
  });
});
