"use client";

import { useLayoutEffect, type RefObject } from "react";
import { fitZoom } from "@/lib/tree-view";

/**
 * 한쪽 가지(inner) 전체가 스크롤 영역(box)의 가로 폭에 다 들어가도록, 넘칠 때 그 가지 전체를 줄인다(side 요소의 CSS 변수 --tree-zoom).
 * 영역의 높이도 CSS 변수(--tree-area-h)로 알려서, 가지의 가지가 자기 스크롤을 갖는 높이 한도를 정하게 한다.
 * 가지가 아무리 깊이·길게 뻗어도 좌우 끝이 잘리지 않게 하는 장치다. 다시 접히거나 창이 커지면 1 로 돌아온다.
 *
 * 폭을 쟀을 때 이미 줄어든 상태면 값이 섞이므로, 잴 때만 배율을 1 로 돌려서(같은 프레임 안이라 화면에는 안 보인다) 원래 폭을 읽는다.
 * 계산은 requestAnimationFrame 으로 미뤄서 ResizeObserver 콜백 안에서 크기를 바꾸는 일(ResizeObserver loop 경고)을 피한다.
 */
export function useFitWidth(side: RefObject<HTMLElement | null>, box: RefObject<HTMLElement | null>, inner: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const s = side.current;
    const b = box.current;
    const i = inner.current;
    if (!s || !b || !i) return;

    let raf = 0;
    const fit = () => {
      raf = 0;
      s.style.setProperty("--tree-area-h", `${b.clientHeight}px`); // 가지의 가지(중첩 열)의 최대 높이를 정하는 데 쓴다
      s.style.setProperty("--tree-zoom", "1");
      const z = fitZoom(i.offsetWidth, b.clientWidth);
      if (z !== 1) s.style.setProperty("--tree-zoom", String(z));
    };
    const schedule = () => {
      if (!raf) raf = requestAnimationFrame(fit);
    };

    fit();
    const ro = new ResizeObserver(schedule);
    ro.observe(i);
    ro.observe(b);
    return () => {
      ro.disconnect();
      if (raf) cancelAnimationFrame(raf);
    };
  }, [side, box, inner]);
}
