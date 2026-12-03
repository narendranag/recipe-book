---
id: deploy
title: Deploy
order: 3
summary: "How the site is hosted on Cloudflare Workers, how a push deploys it, and how to check a deploy."
status: stable
updated: 2026-10-24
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

The Worker `recipe-book`, built with OpenNext (`@opennextjs/cloudflare`), serves recipes.nag.family as a custom domain and https://recipe-book.narendranag-cd1.workers.dev. Vercel hosted the site until 2026-10-21; that project is deleted, so there is no fallback.

| File                  | What it sets                                                                              |
| --------------------- | ----------------------------------------------------------------------------------------- |
| `wrangler.jsonc`      | The Worker, its assets, and the custom domain (`routes`, `custom_domain: true`); no secrets |
| `open-next.config.ts` | The static-assets incremental cache: read-only, so no ISR                                 |
| `public/_headers`     | `/_next/static/*` immutable                                                               |

Pages read `fs` at build time and would fail if rendered per request, which is why the cache is the static-assets one. A new recipe needs a rebuild.

## How a change reaches production

`.github/workflows/deploy.yml` runs `pnpm run deploy` on every push to `main`, using the repo secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. The sync bots push to `main` too (see [The sources](02-recipes.md#the-sources)), so their recipes deploy without review. Work that isn't ready goes on a branch.

CI is `.github/workflows/ci.yml` (fleet-ci 2, from `ci-sync .`, adapted to this repo): the test-change check, lint, typecheck and the build, on any push or pull request that changes more than Markdown or `docs/`. `just deploy` refuses unless that run is green for the commit (`scripts/ci-green.sh`). `just setup` turns on the pre-push and gitleaks hooks in `.githooks/`.

## Commands

The `justfile` wraps these: `just setup` (`pnpm install --frozen-lockfile`), `just test` (the build), `just lint` (`tsc --noEmit`, ESLint, `docs-build --check docs`), `just run`, `just build`, `just preview`, `just deploy` (then `just smoke`), `just smoke`.

## Health check

`GET /api/health` (`src/app/api/health/route.ts`) answers 200 `{"ok": true, "version": "<git sha>"}` with `Cache-Control: no-store`. It is the one route rendered per request; it reads nothing, because the site has no database, secrets or runtime env. The sha is baked in at build by `next.config.ts` (`GITHUB_SHA` in CI, `git rev-parse HEAD` locally). `ops-check` polls it hourly on the Studio; `just smoke` checks it on production, or on `SMOKE_URL` (for example `SMOKE_URL=http://localhost:8787 just smoke` against `just preview`).

## Errors

Errors go to crashyard (https://crashyard.marain.space, project `recipe-book`), the fleet's error tracker. The Worker uses it as its Tail Worker (`tail_consumers` in `wrangler.jsonc`, since 2026-11-24), so any run that throws or is stopped for CPU or memory becomes an issue there. A run that succeeds sends nothing. There is no Sentry SDK. If one is added later (for browser errors or source maps), turn off crashyard's tail reporting with `crashyard project set recipe-book --no-worker-exceptions`, or every error arrives twice.

| Command            | Does                                                     |
| ------------------ | -------------------------------------------------------- |
| `pnpm run dev`     | Next dev server at http://localhost:3000                 |
| `pnpm run build`   | Next build; fails on a duplicate slug                    |
| `pnpm run lint`    | ESLint                                                   |
| `pnpm run preview` | OpenNext build run under workerd, the local Worker test  |
| `pnpm run deploy`  | OpenNext build and deploy to Workers                     |

Test the Worker with `pnpm run preview`, not `wrangler dev` after a build: prerendered pages only reach `.open-next/assets` in OpenNext's populate-cache step, which preview and deploy run.

pnpm runs build scripts only for the packages `allowBuilds` in `pnpm-workspace.yaml` lists true (`esbuild`, `workerd`); a new one fails `pnpm install` until it is listed.

## Checking a deploy

Request every route key in `.next/prerender-manifest.json` and expect 200. Keys can hold non-ASCII characters, so encode each once with `encodeURI(decodeURI(key))`. A badly formed URL such as `/recipe/%E0%A4` returns 500 from Next's router before page code runs; that is expected.

The custom domain attach is refused (code 100117) while a DNS record Cloudflare doesn't manage exists for the hostname, and `override_existing_dns_record` doesn't change that.
