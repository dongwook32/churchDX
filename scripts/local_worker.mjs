// Exercise the actual Sites build with isolated local Auth and FastAPI only.
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { parseEnv } from "node:util";
import worker from "../deploy/demo-site/dist/server/index.js";

const local = parseEnv(readFileSync(new URL("../.env", import.meta.url), "utf8"));
if (local.APP_ENV !== "development" || local.SUPABASE_URL !== "http://127.0.0.1:54321" ||
    !local.SUPABASE_PUBLISHABLE_KEY) throw Error("격리된 로컬 Supabase가 필요합니다.");

const origin = "http://127.0.0.1:3000";
const env = {
  SUPABASE_URL: "https://local-check.supabase.co",
  CHURCH_API_URL: "https://local-check.onrender.com",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_local_check",
};
const send = globalThis.fetch;
globalThis.fetch = (input, init) => {
  const url = new URL(input);
  const auth = url.origin === env.SUPABASE_URL;
  if (!auth && url.origin !== env.CHURCH_API_URL) throw Error("외부 요청 차단");
  const headers = new Headers(init.headers);
  if (auth && headers.get("apikey") === env.SUPABASE_PUBLISHABLE_KEY)
    headers.set("apikey", local.SUPABASE_PUBLISHABLE_KEY);
  const base = auth ? local.SUPABASE_URL : "http://127.0.0.1:8100";
  return send(base + url.pathname + url.search, { ...init, headers, duplex: "half", redirect: "manual" });
};

createServer(async (incoming, outgoing) => {
  if (incoming.headers.host !== "127.0.0.1:3000") return outgoing.writeHead(403).end();
  try {
    const {method, headers} = incoming;
    const body = ["GET","HEAD"].includes(method) ? undefined : incoming;
    const request = new Request(origin + incoming.url, { method, headers, body, duplex: "half" });
    const response = await worker.fetch(request, env);
    outgoing.writeHead(response.status, Object.fromEntries(response.headers));
    outgoing.end(Buffer.from(await response.arrayBuffer()));
  } catch {
    outgoing.writeHead(500).end();
  }
}).listen(3000, "127.0.0.1", () => console.log(origin));
