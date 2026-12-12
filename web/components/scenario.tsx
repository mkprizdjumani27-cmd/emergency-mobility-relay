"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

const KEY = "emr.scenario";
const DEFAULT = "hyderabad";

const Ctx = createContext<{ id: string; setId: (id: string) => void }>({ id: DEFAULT, setId: () => {} });

/** The selected scenario lives in the URL (?s=) so a link reopens the same view; the last pick is remembered. */
export function ScenarioProvider({ children }: { children: ReactNode }) {
  const [id, setIdState] = useState(DEFAULT);

  useEffect(() => {
    const fromUrl = new URLSearchParams(window.location.search).get("s");
    let saved: string | null = null;
    try { saved = localStorage.getItem(KEY); } catch { /* storage blocked */ }
    const next = fromUrl || saved;
    if (next && next !== DEFAULT) setIdState(next);
  }, []);

  const setId = useCallback((next: string) => {
    setIdState(next);
    try { localStorage.setItem(KEY, next); } catch { /* storage blocked */ }
    const url = new URL(window.location.href);
    url.searchParams.set("s", next);
    window.history.replaceState(null, "", url);
  }, []);

  return <Ctx.Provider value={{ id, setId }}>{children}</Ctx.Provider>;
}

export const useScenario = () => useContext(Ctx);
