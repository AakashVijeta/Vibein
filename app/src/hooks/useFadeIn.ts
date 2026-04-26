import { useEffect, useRef } from "react";
import { gsap } from "gsap";

export function useFadeIn<T extends HTMLElement = HTMLDivElement>(delay = 0) {
  const ref = useRef<T | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    gsap.fromTo(
      ref.current,
      { opacity: 0, y: 10 },
      { opacity: 1, y: 0, duration: 0.35, ease: "power2.out", delay }
    );
  }, [delay]);
  return ref;
}
