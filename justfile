# justfile — setup / test / lint / run are the contract every repo keeps (~/claude-computer/docs/DEV-GUIDELINES.md).

setup:
    pnpm install --frozen-lockfile
    git config core.hooksPath .githooks
    pnpm exec playwright install chromium webkit

# vinext dev server in workerd (`cf dev`).
dev:
    pnpm run dev

run: dev

build:
    pnpm run build

# The YouTube sync's data-loss guard, then the build: it prerenders every page and fails on a duplicate slug or a page
# that didn't render.
test:
    uv run --no-project --with pyyaml --with requests python scripts/test_ingest_youtube.py
    heavy -- pnpm test

# Typecheck, ESLint, then the docs standard.
lint:
    pnpm typecheck
    pnpm run lint
    docs-build --check docs

# The production build served under workerd (vite preview): the local Worker test.
preview:
    pnpm run preview

# End to end in Chromium and WebKit, against the build under workerd (port 4318).
e2e:
    heavy -- pnpm exec playwright test

# The E2E suite in deploy mode: a fresh server on its own port, one suite at a time, stamping this commit on success.
e2e-full:
    scripts/e2e-deploy.sh --force

# The full local suite, run in a clean worktree of HEAD by `just verify` (scripts/verify.sh), once per code
# fingerprint: install, types, ESLint and the docs standard, the sync guard test and the build, then the E2E suite
# on that build. Recipes count as code.
verify-suite:
    pnpm install --frozen-lockfile
    just lint
    just test
    E2E_PREBUILT=1 scripts/e2e-deploy.sh --force

# The full suite once for this code (HEAD, committed and clean): skipped when this code already passed, reruns with
# --force. `just deploy` calls it through scripts/ship-gate.sh.
verify *args:
    scripts/verify.sh {{ args }}

# Production, and the only way there: main, clean and pushed, with the full local suite passed for this code
# (scripts/ship-gate.sh prod); then vinext build + `cf deploy --prebuilt` to Workers, and smoke. Recipes that the sync
# commits to main go live here: `git pull` first.
# `just deploy --skip-verify` is the owner's alone (the gate refuses it in a Claude session).
# The gate's E2E_STATUS line is printed, not shipped: `cf deploy` has no --var.
deploy $skip_verify="":
    #!/usr/bin/env bash
    set -euo pipefail
    scripts/ship-gate.sh prod ${skip_verify:+"$skip_verify"}
    secrets exec --only CLOUDFLARE_API_TOKEN=env.cloudflare_api_token,CLOUDFLARE_ACCOUNT_ID=env.cloudflare_account_id -- pnpm run deploy
    just smoke

# Production's /api/health must answer ok (ops-check polls the same route). SMOKE_URL overrides it.
smoke url=env_var_or_default("SMOKE_URL", "https://recipes.nag.family"):
    curl -fsS --retry 6 --retry-delay 5 --retry-all-errors "{{ url }}/api/health" | tee /dev/stderr | jq -e '.ok == true' > /dev/null
