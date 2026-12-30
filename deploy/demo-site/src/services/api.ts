import { createClient } from "@supabase/supabase-js";
const env = import.meta.env;
const config = (name: string) =>
  document.querySelector<HTMLMetaElement>(`meta[name="church-${name}"]`)?.content;
export const auth = createClient(
  new URL(config("url") || env.VITE_SUPABASE_URL, location.origin).href,
  config("key") || env.VITE_SUPABASE_PUBLISHABLE_KEY,
).auth;

async function request(path: string, method = "GET", body?: unknown) {
  const token = (await auth.getSession()).data.session?.access_token;
  if (!token) throw Error("로그인이 필요합니다.");
  const form = body instanceof FormData;
  const r = await fetch((env.VITE_API_BASE_URL || "") + "/api" + path, {
    method,
    cache: "no-store",
    headers: {
      Authorization: "Bearer " + token,
      ...(form ? {} : { "Content-Type": "application/json" }),
    },
    body: form ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    const data = await r.json().catch(() => null);
    throw Object.assign(Error(data?.detail || "서버에 연결할 수 없습니다."), {
      temporary: [502, 503, 504].includes(r.status),
    });
  }
  return r;
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  return (await request(path, method, body)).json();
}
export async function original(id: string) {
  return (await request("/documents/" + id + "/download")).blob();
}
