import type { Metadata } from "next";
import { TreeApp } from "./TreeApp";

// 부모 레이아웃(상성 진단소)의 metadata 와 얕게 합쳐지므로, openGraph 도 여기서 다시 정해야 공유 미리보기가 이 화면 것이 된다.
export const metadata: Metadata = {
  title: "독일어 단어 가지치기 트리",
  description: "독일어 단어 하나가 앞에 오는 합성어는 오른쪽으로, 뒤에 오는 합성어는 왼쪽으로 가지를 뻗어 보여 줘요. 자주 쓰는 말일수록 카드가 커요.",
  openGraph: {
    title: "독일어 단어 가지치기 트리",
    description: "이 단어가 들어간 말을 가지처럼 뻗어 보세요",
  },
};

export default function TreePage() {
  return <TreeApp />;
}
