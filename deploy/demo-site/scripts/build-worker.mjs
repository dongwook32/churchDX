// Build one Worker module using the web output. Only public browser files are embedded.
import { readFileSync, mkdirSync, readdirSync, writeFileSync, copyFileSync } from "node:fs";
import { extname, join, relative, sep } from "node:path";
import { gzipSync } from "node:zlib";

const types = {
  ".js":"text/javascript; charset=utf-8", ".css":"text/css; charset=utf-8",
  ".html":"text/html; charset=utf-8", ".webmanifest":"application/manifest+json",
  ".png":"image/png", ".svg":"image/svg+xml", ".woff2":"font/woff2",
};
const files = {};
const root = ".web-output";
for (const file of readdirSync(root, {recursive:true, withFileTypes:true})) {
  if (!file.isFile()) continue;
  const path = join(file.parentPath, file.name);
  const name = "/" + relative(root,path).split(sep).join("/");
  const type = types[extname(name)];
  if (!type || name.includes("/.")) throw Error("Unexpected web asset: "+name);
  const data = readFileSync(path);
  if (data.includes("sb_secret_") || data.includes("DEMO_PASSWORD") || data.includes("127.0.0.1:54321"))
    throw Error("Unexpected configuration in web bundle");
  files[name] = [type, data.toString("base64")];
}
if (!files["/index.html"] || !files["/sw.js"]) throw Error("Missing application shell");
const code = "const files = "+JSON.stringify(files)+";\n"+readFileSync("worker/entry.js","utf8");
mkdirSync("dist/server",{recursive:true});
mkdirSync("dist/.openai",{recursive:true});
copyFileSync(".openai/hosting.json","dist/.openai/hosting.json");
writeFileSync("dist/server/index.js",code);
console.log("Bundled",Object.keys(files).length,"web files,",gzipSync(code).length,"bytes compressed");
