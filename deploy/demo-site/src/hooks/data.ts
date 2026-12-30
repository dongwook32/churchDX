import { useState, useEffect, createContext, useContext } from "react";
import { api } from "../services/api";
import type { Me } from "../types";
export const Context = createContext<{ me: Me; refresh: () => void }>(null!);
export const useMe = () => useContext(Context).me;
export function useData<T>(path: string) {
  const [value, set] = useState<T>(),
    [error, fail] = useState(""),
    [n, tick] = useState(0);
  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    const started = Date.now();
    set(undefined);
    fail("");
    function load() {
      api<T>(path)
        .then((x) => {
          if (active) set(x);
        })
        .catch((e) => {
          // Only replay the read-only profile request while the free instance wakes.
          if (active && path === "/me" && e?.temporary && Date.now() - started < 65000) {
            timer = window.setTimeout(load, 5000);
            return;
          }
          if (active) fail(e.message);
        });
    }
    if (path) load();
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [path, n]);
  return { value, error, reload: () => tick((x) => x + 1) };
}
