// 단어 트리(/tree, /tree-en)는 잠시 닫아 둔다. 화면과 API 코드는 그대로 두고, 들어오는 길만 메인으로 돌린다.
// 다시 열려면 TREE_ENABLED 를 true 로 바꾸고, dev-all.mjs 의 TREE_ENABLED 도 true 로 바꾼다.
const TREE_ENABLED = false;

/** @type {import('next').NextConfig} */
const nextConfig = {
  async redirects() {
    if (TREE_ENABLED) return [];
    // ?tree=paused 를 붙여 보낸다: 메인 화면이 이 표시를 보고 안내를 띄운다 (원래 주소의 ?w= 로 진단이 시작되지 않게)
    return ["/tree/:path*", "/tree-en/:path*", "/api/tree/:path*", "/api/tree-en/:path*"].map((source) => ({
      source,
      destination: "/?tree=paused",
      permanent: false,
    }));
  },
};

export default nextConfig;
