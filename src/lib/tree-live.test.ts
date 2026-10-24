import { describe, expect, it } from "vitest";
import { GET as branchesRoute } from "../app/api/tree/branches/route";
import { GET as healthRoute } from "../app/api/tree/health/route";
import { GET as treeRoute } from "../app/api/tree/route";
import { fetchBranches, fetchTree } from "./tree-client";
import { BranchesQuerySchema, TreeQuerySchema } from "./tree-schema";

/**
 * 계약 테스트: 실제 조회 서비스가 돌려주는 값이 zod 스키마에 맞는지 본다.
 * 서비스가 떠 있어야 하므로 평소엔 건너뛴다.   tree\run-tree-service.bat 을 띄운 뒤:  TREE_LIVE=1 npx vitest run src/lib/tree-live.test.ts
 */
describe.skipIf(!process.env.TREE_LIVE)("조회 서비스 계약 (TREE_LIVE=1)", () => {
  const ask = (word: string) => fetchTree(TreeQuerySchema.parse({ word }));

  it("여러 모양의 입력이 모두 스키마를 통과한다", async () => {
    for (const word of ["Regen", "regenschirm", "Sonnenschirm", "Schirme", "Arbeitslosenversicherung", "Regenschirmständer", "Liebesbriefschreiber", "Hauptverteiler", "Fußball", "Asdfgh"]) {
      const r = await ask(word);
      expect(r.elements.length, word).toBeGreaterThan(0);
    }
  });

  it("합성어는 요소와 경계별 연결요소를 준다", async () => {
    const r = await ask("Arbeitslosenversicherung");
    expect(r.status).toBe("compound");
    expect(r.links).toEqual(["s", "en"]);
    expect(r.elements.map((e) => e.text)).toEqual(["arbeit", "los", "Versicherung"]);
  });

  it("쪼갤 수 없다고 판단한 입력은 unverified 와 분석기 요소를 준다", async () => {
    const r = await ask("Liebesbriefschreiber");
    expect(r.status).toBe("unverified");
    expect(r.analyzerParts).toEqual(["Liebe", "Brief", "Schreibe"]);
  });

  it("Regen 의 오른쪽 가지에 Regenschirm 이 있고, 카드를 눌러 한 단계 더 뻗는다", async () => {
    const regen = (await ask("Regen")).elements[0];
    const card = regen.head.items.find((i) => i.key === "regenschirm");
    expect(card).toMatchObject({ part: "Schirm", link: "", via: "lemma" });
    expect(card!.more.head).toBeGreaterThan(0);
    const next = await fetchBranches(BranchesQuerySchema.parse({ key: card!.key, side: "head" }));
    expect(next.items.map((i) => i.key)).toContain("regenschirmständer");
  });

  it("연결요소가 가지에 실려 온다", async () => {
    const sonne = (await ask("Sonne")).elements[0];
    expect(sonne.head.items.find((i) => i.key === "sonnenschein")?.link).toBe("n");
  });

  it("Next 라우트를 거쳐도 같은 결과다", async () => {
    const res = await treeRoute(new Request("http://localhost/api/tree?word=Regenschirm"));
    expect(res.status).toBe(200);
    const res2 = await branchesRoute(new Request("http://localhost/api/tree/branches?key=regen&side=tail&limit=5"));
    expect((await res2.json()).items.length).toBeLessThanOrEqual(5);
    expect(await (await healthRoute()).json()).toEqual({ alive: true, index: true });
  });
});
