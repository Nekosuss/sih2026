import { useLayoutEffect, useRef, type ReactNode } from "react";
import anime from "animejs";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface RevealProps {
  children: ReactNode;
  delay?: number;
  y?: number;
  className?: string;
}

/** Fades + slides children up once they scroll into view. No-ops entirely under reduced motion. */
export function Reveal({ children, delay = 0, y = 24, className }: RevealProps) {
  const ref = useRef<HTMLDivElement>(null);
  const reduceMotion = useReducedMotion();

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || reduceMotion) return;

    el.style.opacity = "0";
    el.style.transform = `translateY(${y}px)`;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            anime({
              targets: el,
              opacity: [0, 1],
              translateY: [y, 0],
              duration: 750,
              delay,
              easing: "easeOutCubic",
            });
            observer.unobserve(el);
          }
        }
      },
      // Generous bottom margin so content near the fold reveals as soon as it's within
      // reach, not only once actually scrolled into view — a panel sitting just below an
      // unscrolled viewport should never end up permanently stuck invisible.
      { threshold: 0, rootMargin: "0px 0px 300px 0px" }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [reduceMotion, delay, y]);

  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  );
}
