"use client";
/* Roll, ported from the ornyx voice-agent dashboard (motion/roll-text.ts + rolling-number.tsx). A number that changes
   rolls to its new value on a drum: only the digits that changed turn, from the right, 440 ms each, 45 ms later per
   place. At rest the element holds plain text, so screen readers and copy-paste see the real value. */
import { createElement, useLayoutEffect, useRef, type CSSProperties } from "react";
import { MK, reduce } from "./kit";

type Parts = { lead: string; whole: string; frac: string; tail: string };
const parts = (t: string): Parts => {
  const m = /^(\D*)(\d(?:[\s\S]*\d)?)?([\s\S]*)$/.exec(t)!, b = m[2] || "", f = /^(.*\d)([.]\d+)$/.exec(b);
  return { lead: m[1], whole: f ? f[1] : b, frac: f ? f[2] : "", tail: m[3] };
};
const num = (t: string) => { const q = parts(t); return parseFloat((/[-−]/.test(q.lead) ? "-" : "") + (q.whole + q.frac).replace(/[^\d.]/g, "")) || 0; };
const slots = (from: string, to: string): [string, string, number][] => {
  const a = parts(from), b = parts(to), ni = Math.max(a.whole.length, b.whole.length), nf = Math.max(a.frac.length, b.frac.length), out: [string, string, number][] = [];
  if (a.lead || b.lead) out.push([a.lead, b.lead, ni + nf]);
  for (let i = 0; i < ni; i++) out.push([a.whole[a.whole.length - ni + i] || "", b.whole[b.whole.length - ni + i] || "", ni + nf - 1 - i]);
  for (let i = 0; i < nf; i++) out.push([a.frac[i] || "", b.frac[i] || "", nf - 1 - i]);
  if (a.tail || b.tail) out.push([a.tail, b.tail, 0]);
  return out;
};

function drum(el: HTMLElement, from: string, to: string) {
  const s = num(to) >= num(from) ? 1 : -1, wrap = document.createElement("span");
  wrap.className = "rl";
  for (const [f, t, place] of slots(from, to)) {
    if (f === t) { wrap.append(t); continue; }
    const sl = document.createElement("span"), inn = document.createElement("span");
    sl.className = "rl-s"; sl.dataset.from = f; sl.dataset.place = String(place);
    if (!f) sl.dataset.grow = "in"; else if (!t) sl.dataset.grow = "out";
    inn.className = "rl-i"; inn.textContent = t; sl.append(inn); wrap.append(sl);
  }
  el.replaceChildren(wrap);
  const anims: Animation[] = [];
  wrap.querySelectorAll<HTMLElement>(".rl-s").forEach(sl => {
    const o: KeyframeAnimationOptions = { duration: MK.surface, delay: Math.min(+sl.dataset.place!, 12) * 45, easing: MK.out, fill: "both" };
    anims.push(sl.animate([{ transform: "rotateX(0deg)", opacity: 1 }, { transform: `rotateX(${s * 90}deg)`, opacity: 0 }], { ...o, pseudoElement: "::before" }));
    anims.push((sl.firstChild as HTMLElement).animate([{ transform: `rotateX(${-s * 90}deg)`, opacity: 0 }, { transform: "rotateX(0deg)", opacity: 1 }], o));
    if (sl.dataset.grow) {
      const w = sl.getBoundingClientRect().width.toFixed(2) + "px";
      anims.push(sl.animate(sl.dataset.grow === "in" ? [{ width: "0px" }, { width: w }] : [{ width: w }, { width: "0px" }], o));
    }
  });
  return Promise.all(anims.map(a => a.finished));
}

const pending = new WeakMap<HTMLElement, string>();
const busy = new WeakSet<HTMLElement>();

export function rollText(el: HTMLElement, from: string, to: string) {
  if (from === to || reduce.matches) { el.textContent = to; return; }
  if (busy.has(el)) { pending.set(el, to); return; }
  busy.add(el);
  drum(el, from, to).then(() => {
    busy.delete(el);
    const next = pending.get(el);
    pending.delete(el);
    if (next != null && next !== to) rollText(el, to, next);
    else el.textContent = to;
  }, () => { busy.delete(el); el.textContent = to; });
}

export function RollText({ text, as = "span", className, style }: { text: string; as?: "span" | "b" | "strong" | "div"; className?: string; style?: CSSProperties }) {
  const el = useRef<HTMLElement>(null);
  const first = useRef(text).current;
  const shown = useRef(text);
  useLayoutEffect(() => {
    const node = el.current;
    if (!node || shown.current === text) return;
    const from = shown.current;
    shown.current = text;
    if (!node.offsetParent) { node.textContent = text; return; }
    rollText(node, from, text);
  }, [text]);
  return createElement(as, { ref: el, className, style, suppressHydrationWarning: true }, first);
}

/** Counts up from zero the first time it appears, then rolls on every change. */
export function Num({ value, format = (n: number) => n.toLocaleString("en-GB"), className }: { value: number; format?: (n: number) => string; className?: string }) {
  return <RollText text={format(value)} className={className} />;
}
