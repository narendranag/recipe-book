// After `cf build`: every page must have prerendered. vinext skips a page whose render throws (or that
// it decides is dynamic) and still exits 0, and a page left to the Worker is not the snapshot we checked,
// so fail the build instead: no route may error, and home, every recipe and at least one category must
// be rendered.
import { readFileSync, readdirSync } from "node:fs";

const manifest = JSON.parse(readFileSync("dist/server/vinext-prerender.json", "utf8"));
const routes = manifest.routes;
const rendered = routes.filter((r) => r.status === "rendered");
const count = (route) => rendered.filter((r) => r.route === route).length;
const recipeFiles = readdirSync("content/recipes", { recursive: true }).filter((f) => f.endsWith(".mdx")).length;

const problems = [];
for (const r of routes.filter((r) => r.status === "error")) problems.push(`${r.path ?? r.route}: ${r.error}`);
if (count("/") !== 1) problems.push("/ was not rendered");
if (count("/recipe/:slug") !== recipeFiles)
  problems.push(`/recipe/:slug rendered ${count("/recipe/:slug")} pages for ${recipeFiles} recipe files`);
if (count("/category/:category") === 0) problems.push("/category/:category rendered no pages");

for (const p of problems) console.error(`prerender failed: ${p}`);
if (problems.length > 0) process.exit(1);
console.log(`prerender ok: ${rendered.length} pages (${recipeFiles} recipes)`);
