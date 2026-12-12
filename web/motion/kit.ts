/* Motion kit, ported from the ornyx voice-agent dashboard (web/src/motion/kit.ts) with its curves and lengths kept.
   Every move is a Web Animations call that starts from where the element is, so it can turn round mid-way.
   Everything returns early under reduced motion. */

type Els = Iterable<Element> | ArrayLike<Element>;
const list = (els: Els): HTMLElement[] => Array.from(els as ArrayLike<Element>) as HTMLElement[];

let reduceOS: MediaQueryList | null = null;
export const reduce = {
  get matches(): boolean {
    if (typeof window === "undefined") return true;
    reduceOS ??= matchMedia("(prefers-reduced-motion: reduce)");
    return reduceOS.matches;
  },
};

export const EASE = "cubic-bezier(.22,1,.36,1)";

export const MK = {
  out: "cubic-bezier(.22,1,.36,1)",
  sheet: "cubic-bezier(.45,0,.2,1)",
  layout: "cubic-bezier(.4,0,.2,1)",
  settle: "cubic-bezier(.2,0,0,1)",
  exit: "cubic-bezier(.4,0,1,1)",
  piece: 300,
  surface: 440,
  long: 600,
  fade: 140,
} as const;

/** Rows and list items: rise 8px and fade, one after another. */
export const stagger = (els: Els, delay = 0, step = 32, cap = 10) => {
  if (reduce.matches) return;
  list(els).forEach((el, i) =>
    el.animate([{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], {
      duration: 380, delay: delay + Math.min(i, cap) * step, easing: EASE, fill: "backwards",
    }));
};

/** The helmet rule: big shapes first, then their headings, then their rows. Content is on screen within ~150 ms. */
export const choreo = (shells: Els, heads: Els = [], items: Els = [], d = 0) => {
  if (reduce.matches) return;
  const sh = list(shells), hd = list(heads), it = list(items);
  sh.forEach((el, i) => el.animate([{ opacity: 0, transform: "translateY(6px) scale(.99)" }, { opacity: 1, transform: "none" }], { duration: 300, delay: d + Math.min(i, 4) * 30, easing: MK.out, fill: "backwards" }));
  const t = d + 40 + Math.min(Math.max(0, sh.length - 1), 4) * 30;
  hd.forEach((el, i) => el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, delay: t + Math.min(i, 6) * 15, easing: MK.settle, fill: "backwards" }));
  it.forEach((el, i) => el.animate([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], { duration: 260, delay: t + 30 + Math.min(i, 12) * 12, easing: MK.out, fill: "backwards" }));
};

/** Bars grow from the baseline, left to right. */
export const riseBars = (root: Element, delay = 0) => {
  if (reduce.matches) return;
  root.querySelectorAll("g.col-g").forEach((g, i) =>
    g.animate([{ transform: "scaleY(0)" }, { transform: "scaleY(1)" }], { duration: 480, delay: delay + i * 12, easing: EASE, fill: "backwards" }));
};

/** The block repeat is printed row by row, like a block pressed across cloth: each block lands with a small press. */
export const stamp = (els: Els, cols: number, delay = 0) => {
  if (reduce.matches) return;
  list(els).forEach((el, i) => {
    const row = Math.floor(i / Math.max(cols, 1)), col = i % Math.max(cols, 1);
    el.animate(
      [
        { opacity: 0, transform: "scale(1.06)", filter: "blur(2px)" },
        { opacity: 1, transform: "scale(.985)", filter: "blur(0)", offset: 0.6 },
        { opacity: 1, transform: "none", filter: "blur(0)" },
      ],
      { duration: 420, delay: delay + row * 90 + col * 28, easing: MK.out, fill: "backwards" },
    );
  });
};
