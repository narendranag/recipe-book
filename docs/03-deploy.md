---
id: deploy
title: Deploy
order: 3
summary: "How the site is hosted on Cloudflare Workers, how `just deploy` ships it, and how to check a deploy."
status: stable
updated: 2026-12-22
audience: [developers]
depends_on: [index, overview]
related: [recipes]
defines: []
answers:
  - Where does the site run?
  - How does a change reach production?
  - How do I test the Worker locally?
  - How do I check that a deploy worked?
---

# Deploy

## Where it runs

The Worker `recipe-book` serves recipes.nag.family as a custom domain and https://recipe-book.narendranag-cd1.workers.dev. Since 2026-12-09 it is built with vinext (Next.js on Vite, `vinext`) and deployed with Cloudflare's `cf` CLI; OpenNext and Wrangler are gone, because `cf` refuses OpenNext builds. Vercel hosted the site until 2026-10-21; that project is deleted, so there is no fallback.

| File                   | What it sets                                                                                      |
| ---------------------- | ------------------------------------------------------------------------------------------------- |
| `cloudflare.config.ts` | The Worker: name, compatibility, assets, the custom domain (`domains`), crashyard as Tail Worker; no secrets |
| `vite.config.ts`       | vinext with the Static Assets response cache: every page prerendered at build, read-only, so no ISR |
| `public/_headers`      | `/_next/static/*` immutable                                                                       |

Every page is prerendered at build time and served from Workers Static Assets. `src/lib/recipes.ts` bundles `content/recipes/**/*.mdx` into the build (`import.meta.glob`), since the Worker has no filesystem, so a page the Worker renders itself (an unknown slug, which answers 404) still sees every recipe. A new recipe needs a rebuild.

## How a change reaches production

`just deploy`, run by hand, is the only way to production; a push to `main` does not deploy. It goes through the local gate, `scripts/ship-gate.sh prod`: on `main`, clean, equal to `origin/main`, and with the full suite passed for this code. Then it runs the build, `cf deploy --prebuilt` and `just smoke`. `just deploy --skip-verify` skips the suite and is the owner's alone.

The full suite is `just verify` (`scripts/verify.sh`): `just verify-suite` in a clean worktree of HEAD, once per code fingerprint. It runs the frozen install, typecheck, ESLint, the docs check, the YouTube sync's guard test and the build, then the Playwright suite (`e2e/`, Chromium and WebKit) against that build under workerd: search to a recipe page, a category page, and an accessibility check of each page visited. A pass is reused until something other than Markdown or `docs/` changes (`.github/ci/config`); recipes count as code, so a new one runs it again. There is no GitHub CI.

The weekly sync ([The sources](02-recipes.md#the-sources)) still commits to `main` from GitHub, where nothing checks it. **Those recipes go live at the next `just deploy`** (`git pull` first), and the suite refuses a broken one.

The gate prints the suite's result as `E2E_STATUS`. It is not shipped to the Worker: `cf deploy` has no `--var`.

`just setup` turns on the pre-push and gitleaks hooks in `.githooks/` and installs Playwright's browsers.

## Commands

The `justfile` wraps these: `just setup` (`pnpm install --frozen-lockfile`), `just test` (the sync guard test and the build), `just lint` (`tsc --noEmit`, ESLint, `docs-build --check docs`), `just run`, `just build`, `just preview`, `just e2e` (the Playwright suite on port 4318), `just verify`, `just deploy` (then `just smoke`), `just smoke`.

## Health check

`GET /api/health` (`src/app/api/health/route.ts`) answers 200 `{"ok": true, "version": "<git sha>"}` with `Cache-Control: no-store`. It is the one route rendered per request; it reads nothing, because the site has no database, secrets or runtime env. The sha is baked in at build by `next.config.ts` (`git rev-parse HEAD`). `ops-check` polls it hourly on the Studio; `just smoke` checks it on production, or on `SMOKE_URL` (for example `SMOKE_URL=http://localhost:8787 just smoke` against `just preview`).

## Errors

Errors go to crashyard (https://crashyard.marain.space, project `recipe-book`), the fleet's error tracker. The Worker uses it as its Tail Worker (`tailConsumers` in `cloudflare.config.ts`, since 2026-11-24), so any run that throws or is stopped for CPU or memory becomes an issue there. A run that succeeds sends nothing. There is no Sentry SDK. If one is added later (for browser errors or source maps), turn off crashyard's tail reporting with `crashyard project set recipe-book --no-worker-exceptions`, or every error arrives twice.

| Command            | Does                                                                          |
| ------------------ | ----------------------------------------------------------------------------- |
| `pnpm run dev`     | `cf dev`: the vinext dev server in workerd at http://localhost:5173           |
| `pnpm run build`   | `cf build`, then `scripts/check-prerender.mjs`; fails on a duplicate slug or a page that didn't prerender |
| `pnpm run lint`    | ESLint                                                                        |
| `pnpm run typecheck` | `cf workers types`, then `tsc --noEmit`                                     |
| `pnpm run preview` | The build, served under workerd by `vite preview` at http://localhost:4173   |
| `pnpm run deploy`  | The build, then `cf deploy --prebuilt` (needs `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`) |

vinext skips a page whose render throws and still exits 0, which is why the build runs `scripts/check-prerender.mjs` on `dist/server/vinext-prerender.json`. Image URLs go through `assetUrl()` (`src/lib/url.ts`): some thumbnails have Devanagari names, React puts image URLs into a `Link` preload header, and a header must be ASCII.

pnpm runs build scripts only for the packages `allowBuilds` in `pnpm-workspace.yaml` lists true (`esbuild`, `workerd`); a new one fails `pnpm install` until it is listed.

## Checking a deploy

Request every rendered route in `dist/server/vinext-prerender.json` (its `path`, or `route` when there is no `path`) and expect 200; `/404` answers 404 on purpose. Paths can hold non-ASCII characters, so encode each once with `encodeURI(decodeURI(path))`.

The custom domain attach is refused (code 100117) while a DNS record Cloudflare doesn't manage exists for the hostname, and `override_existing_dns_record` doesn't change that.
