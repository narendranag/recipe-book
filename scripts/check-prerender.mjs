// After `cf build`: every page must have prerendered. vinext skips a page whose render throws and
// still exits 0, and the Worker can't render these pages itself (they read content/ with fs at build
// time), so a skipped page would be a broken page in production. Fails the build instead.
import { readFileSync } from "node:fs";

const manifest = JSON.parse(readFileSync("dist/server/vinext-prerender.json", "utf8"));
const errors = manifest.routes.filter((r) => r.status === "error");
const rendered = manifest.routes.filter((r) => r.status === "rendered");
const home = rendered.some((r) => r.route === "/");

for (const r of errors) console.error(`prerender failed: ${r.path ?? r.route}: ${r.error}`);
if (!home) console.error("prerender failed: / was not rendered");
if (errors.length > 0 || !home) process.exit(1);
console.log(`prerender ok: ${rendered.length} pages`);
