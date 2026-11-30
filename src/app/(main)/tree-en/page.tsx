import type { Metadata } from "next";
import { TreeEnApp } from "./TreeEnApp";

// 부모 레이아웃(상성 진단소)의 metadata 와 얕게 합쳐지므로, openGraph 도 여기서 다시 정해야 공유 미리보기가 이 화면 것이 된다.
export const metadata: Metadata = {
  title: "영어 단어 가지치기 트리",
  description: "영어 단어를 접두사·어근·접미사로 나누고, 그 조각이 앞에 오는 말은 오른쪽으로, 뒤에 오는 말은 왼쪽으로 가지를 뻗어 보여 줘요.",
  openGraph: {
    title: "영어 단어 가지치기 트리",
    description: "trans- · port · -ion … 조각이 들어간 말을 가지처럼 뻗어 보세요",
  },
};

export default function TreeEnPage() {
  return <TreeEnApp />;
}
