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
    set(undefined);
    fail("");
    if (path)
      api<T>(path)
        .then((x) => {
          if (active) set(x);
        })
        .catch((e) => {
          if (active) fail(e.message);
        });
    return () => {
      active = false;
    };
  }, [path, n]);
  return { value, error, reload: () => tick((x) => x + 1) };
}
