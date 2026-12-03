# Tasks — recipe-book

## Now

- [x] **After the move to the Studio** (claude-computer, 2026-12-03, from the system map): docs/03-deploy.md:45 (and docs/index.html:572) says ops-check polls hourly on mini; it runs on the Studio; TASKS.md:13 says the spike runs in a scratch venv on mini: say the Studio; scripts/sync-notes.sh (`make sync-notes`) needs Apple Notes and a launchd job, and no machine has one: record where it runs. The Studio is the primary since 2026-12-02; mini and air are thin clients.
- [ ] **Resume here:** nothing half done. `/api/health` and Next.js 16.4.6 are live (05ee2d6). Waiting on the owner's OK for the Epicure similar-recipes plan (`## Next`) and its two `(owner)` questions. On OK, run the spike in `~/projects/explore/epicure/epicure.md` §Spike (branch `later-2026-10-24` of `narendranag/explore`) in a scratch venv on the Studio, writing nothing into this repo

## Next

- [ ] **E2E for fleet-ci:** no Playwright suite yet, so `ci.yml` runs lint, typecheck and the build only, and `just deploy` has `ci-green.sh` but no `scripts/e2e-deploy.sh` step or `e2e-full` recipe. Add a few `@critical` tests (home, a recipe page, a category, search), then the template's Playwright steps in `ci.yml` and the e2e lines `ci-sync .` lists for the justfile.
- [ ] **Three moderate advisories left** (2026-12-01): glob 13.0.6 (fixed in 14) and minimatch 10.2.6 (fixed in 11), both under `@opennextjs/cloudflare`. Each needs a major bump of a transitive package, so wait for OpenNext to move; drop the matching `overrides` in `pnpm-workspace.yaml` as parents catch up.
- [ ] "Similar recipes" and "swap this ingredient" on recipe pages, from Epicure ingredient embeddings computed at build time — plan ready, owner's OK. The owner asked for it on 2026-10-24 (their answer to Q1 of the Epicure explore). Background: `~/projects/explore/epicure/epicure.md` (branch `later-2026-10-24` of `narendranag/explore`), §Applicability and §Spike; read it there.
  - **What:** a "Similar recipes" row (top 5) on each `/recipe/[slug]` page, and per-ingredient swap hints. Both precomputed into static JSON; nothing runs per request, and the Worker and the site's runtime are unchanged.
  - **Step 1, spike (the note's §Spike, 5 h operator time, 0 USD):** Epicure core vs all-MiniLM-L6-v2 on the 51 recipes, in a scratch venv on the Studio, writing nothing into this repo. The owner judges 20 pairs blind (30 min). Kill it if coverage stays under 70 % after 60 min of mapping. The note's decision tree (adopt / trial / watch / skip) decides whether step 2 happens.
  - **Step 2, build (only on "adopt"):**
    - `scripts/similar_recipes.py`: normalises each `ingredients` line (lowercase, strip quantities and units, exact then fuzzy match to Epicure's 1,790 names, then `scripts/ingredient_aliases.yaml`). It averages each recipe's vectors, ranks by cosine and writes `src/data/similar.json` (slug → top 5, ingredient → nearest names), which is committed. It prints unmapped lines. `make similar`; `sync-recipes.yml` and `sync-notes.sh` run it after `rewrite_recipes.py`.
    - Epicure files are fetched into a git-ignored cache by the script, not committed. `similar.json` is the only artefact.
    - `src/lib/recipes.ts` reads `similar.json`; `src/app/recipe/[slug]/page.tsx` adds the row and a hint under each ingredient. The build fails if `similar.json` names a slug that doesn't exist, and warns on recipes missing from it.
    - A CC BY 4.0 attribution for Epicure in the site footer. `docs/02-recipes.md` gets a "Similar recipes" section; then `docs-build`.
  - **Size:** spike 5 h. Build about 1 day: similar recipes about 5 h, swap hints about 3 h. Upkeep is about 3 min per new recipe for alias mapping (the note's cost model: about 11 h in year 1).
  - **Risks:** free-text mapping is the real cost and recurs with each new recipe; Epicure neighbours show what *pairs* with an ingredient, not what *replaces* it, so swap hints ship only after a cook's review (a reviewed list in the alias file); core and chem draw on FlavorDB (academic use), fine for a family site, but the co-occurrence variant is the clean choice if it ever goes commercial; the bots push to `main`, so an unmapped line must warn, never fail the build.
- [ ] (owner) For the similar-recipes spike: is 30 minutes of blind judging (20 pairs) OK as its only call on your time? Proposed default: yes, scheduled once the spike's lists are ready
- [ ] (owner) Will recipe-book stay a family site? It decides whether Epicure core (FlavorDB, academic use) is acceptable or the co-occurrence variant is needed. Proposed default: family site, so core
- [ ] **Port to the new stack** (from claude-computer, owner 2026-12-01): move from Next 16 + OpenNext to the fleet's stack; target `site` (Astro), or `ssr` if the recipe bots need server routes. See `~/claude-computer/docs/DEV-GUIDELINES.md`, "Build targets".

## Later

- [ ] Review the 21 remaining `npm audit` advisories (build tooling: `@opennextjs/cloudflare` deps, wrangler/miniflare, typescript-eslint); not yet checked whether any reach the deployed Worker

## Done

- [x] ci-sync . to fleet-ci 2 (2026-12-01): pnpm instead of npm, `ci.yml` adapted (no suites yet), hooks, Dependabot config; the 16 high Dependabot alerts fixed with pnpm overrides, security updates on.
- [x] 2026-11-24 Worker reports errors to crashyard as its Tail Worker (crashyard brain's brief): `tail_consumers` in `wrangler.jsonc` (0c285ae), deploy run 45325092582 green at 04:17Z with crashyard listed as a tail consumer, `just smoke` ok; reported to the crashyard session

- [x] 2026-11-22 Upgraded `next` and `eslint-config-next` 16.4.2 → 16.4.6 for 7 moderate advisories (owner's OK); 66/66 routes 200 under `just preview`; deploy run 45039385077 green, 65/65 routes 200 and `just smoke` ok on recipes.nag.family. 21 other `npm audit` advisories remain, all in build tooling (opennext, wrangler, eslint deps)
- [x] 2026-11-22 `/api/health` (ok + git sha) and `just smoke` for ops-check (fleet session's request); checked under workerd with `just preview`; deployed 958d35c (run 45037214102 green), production answers ok and recipes.nag.family is off ops-check's health problem list
- [x] 2026-10-24 justfile (setup, test, lint, run, build, preview, deploy) for the brains standard, round 3 (fleet session's request); setup, test, lint and run checked
- [x] 2026-10-24 Deleted the merged `cloudflare-workers` and `fix/duplicate-slugs` branches, local and origin (owner's OK; both 0 commits ahead of `main`)
- [x] 2026-10-22 Vercel's account-level `nag.family` domain entry removed by the fleet session (`vercel domains rm`, `~/claude-computer/TASKS.md`); `vercel domains ls` shows 0 domains on 2026-10-24
- [x] 2026-10-24 Merged `fix/duplicate-slugs` into `main` (fast-forward to b3f68fc) with the owner's OK; deploy.yml run 40088616018 green; 65/65 real routes 200 on recipes.nag.family
- [x] 2026-10-24 Duplicate slugs: the YouTube `butter-chicken` and `orange-posset` were shadowed by the notes copies. Renamed to `butter-chicken-your-food-lab` and `orange-posset-florency-dias`; `rewrite_recipes.py` now checks slugs across every folder, and the build fails on a duplicate (tested). 51 files, 51 pages. On `fix/duplicate-slugs` (5dd3743, 70c3a8d), not merged
- [x] 2026-10-24 Project docs in `docs/` per the documentation standard: index, overview, recipes, deploy; `docs-build` passes. On `fix/duplicate-slugs` (bf1ad4f)
- [x] 2026-10-21 Retired Vercel: project `recipe-book` deleted, with its deployments and its recipes.nag.family assignment. The account-level `nag.family` domain entry on Vercel was left alone

- [x] 2026-10-21 Cutover: recipes.nag.family serves from the Worker (custom domain). Vercel CNAME deleted and replaced in one script; 63/63 routes 200, immutable /_next/static, http→https, deploy.yml green (run 39545918994). TTFB from mini 0.51 s vs Vercel's 0.11 s (MRS routing)
- [x] 2026-10-21 Production deploy: `cloudflare-workers` merged into `main` (fast-forward) and pushed
- [x] 2026-10-21 Repo secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `ANTHROPIC_API_KEY` set from the store with `deploy-secrets` (fleet session)
- [x] 2026-10-21 Fix 404s on non-ASCII slugs and categories with spaces (decode route params; stop double-encoding category static params)
- [x] 2026-10-20 Port to OpenNext on `cloudflare-workers`: next 16.4.2, OpenNext 1.20.12, wrangler 4.151.3; staged on workers.dev, route-for-route parity with production
- [x] 2026-10-20 Env inventory: Vercel has no env vars or Marketplace storage; the app reads no env. Nothing to copy
- [x] 2026-10-20 Brain: CLAUDE.md + TASKS.md
