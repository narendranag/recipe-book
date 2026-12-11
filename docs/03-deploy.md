---
id: deploy
title: Deploy
order: 3
summary: "How the site is hosted on Cloudflare Workers, how a push deploys it, and how to check a deploy."
status: stable
updated: 2026-12-09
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

`.github/workflows/deploy.yml` runs `pnpm run build` and `cf deploy --prebuilt` on every push to `main`, using the repo secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. The sync bots push to `main` too (see [The sources](02-recipes.md#the-sources)), so their recipes deploy without review. Work that isn't ready goes on a branch.

CI is `.github/workflows/ci.yml` (fleet-ci 4, from `ci-sync . --kind web`, adapted to this repo): the test-change check, lint, typecheck and the build, on any push or pull request that changes more than Markdown or `docs/`. `just deploy` refuses unless that run is green for the commit (`scripts/ci-green.sh`). `just setup` turns on the pre-push and gitleaks hooks in `.githooks/`.

## Commands

The `justfile` wraps these: `just setup` (`pnpm install --frozen-lockfile`), `just test` (the build), `just lint` (`tsc --noEmit`, ESLint, `docs-build --check docs`), `just run`, `just build`, `just preview`, `just deploy` (then `just smoke`), `just smoke`.

## Health check

`GET /api/health` (`src/app/api/health/route.ts`) answers 200 `{"ok": true, "version": "<git sha>"}` with `Cache-Control: no-store`. It is the one route rendered per request; it reads nothing, because the site has no database, secrets or runtime env. The sha is baked in at build by `next.config.ts` (`GITHUB_SHA` in CI, `git rev-parse HEAD` locally). `ops-check` polls it hourly on the Studio; `just smoke` checks it on production, or on `SMOKE_URL` (for example `SMOKE_URL=http://localhost:8787 just smoke` against `just preview`).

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
