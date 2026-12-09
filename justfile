# justfile — setup / test / lint / run are the contract every repo keeps (~/claude-computer/docs/DEV-GUIDELINES.md).

setup:
    pnpm install --frozen-lockfile
    git config core.hooksPath .githooks

# vinext dev server in workerd (`cf dev`).
dev:
    pnpm run dev

run: dev

build:
    pnpm run build

# No unit tests: the build is the test. It prerenders every page and fails on a duplicate slug or a page that didn't render.
test:
    heavy -- pnpm test

# Typecheck, ESLint, then the docs standard.
lint:
    pnpm typecheck
    pnpm run lint
    docs-build --check docs

# The production build served under workerd (vite preview): the local Worker test.
preview:
    pnpm run preview

# vinext build + `cf deploy --prebuilt` to Workers. A push to main already does this (.github/workflows/deploy.yml).
# Refuses unless `ci` is green on main for this commit. No E2E suite yet, so no scripts/e2e-deploy.sh step.
deploy:
    scripts/ci-green.sh
    secrets exec --only CLOUDFLARE_API_TOKEN=env.cloudflare_api_token,CLOUDFLARE_ACCOUNT_ID=env.cloudflare_account_id -- pnpm run deploy
    just smoke

# Production's /api/health must answer ok (ops-check polls the same route). SMOKE_URL overrides it.
smoke url=env_var_or_default("SMOKE_URL", "https://recipes.nag.family"):
    curl -fsS --retry 6 --retry-delay 5 --retry-all-errors "{{ url }}/api/health" | tee /dev/stderr | jq -e '.ok == true' > /dev/null
