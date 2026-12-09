import { bindings, defineConfig, defineWorker } from "cf/config";

// The Worker that serves this app, built by vinext (`cf build`, `cf deploy`). Replaces wrangler.jsonc.
// No secrets: the site reads no env at runtime. The account comes from CLOUDFLARE_ACCOUNT_ID.
export default defineConfig({
  worker: defineWorker({
    name: "recipe-book",
    entrypoint: "vinext/server/fetch-handler",
    // Node.js compatibility is on by default from 2026-08-04, so nodejs_compat is not listed.
    compatibilityDate: "2026-12-09",
    compatibilityFlags: ["global_fetch_strictly_public"],
    workersDev: true,
    domains: ["recipes.nag.family"],
    observability: { enabled: true },
    // crashyard (crashyard.marain.space) is this Worker's Tail Worker: a run that throws or is stopped becomes an issue there.
    tailConsumers: [{ worker: "crashyard" }],
    // From `vinext init`: every request but the hashed build output reaches the Worker, which serves
    // the prerendered pages from /_vinext/static-cache/* (private) through ASSETS.
    assets: {
      htmlHandling: "none",
      notFoundHandling: "none",
      runWorkerFirst: ["/*", "!/_next/static/*", "!/*/_next/static/*"],
    },
    env: {
      ASSETS: bindings.assets(),
    },
  }),
});
