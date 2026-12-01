# justfile — setup / test / lint / run are the contract every repo keeps (~/claude-computer/docs/DEV-GUIDELINES.md).

setup:
    pnpm install --frozen-lockfile
    git config core.hooksPath .githooks

dev:
    pnpm run dev

run: dev

build:
    pnpm run build

# No unit tests: the build is the test. It prerenders every recipe and fails on a duplicate slug.
test:
    heavy -- pnpm test

# Typecheck, ESLint, then the docs standard.
lint:
    pnpm typecheck
    pnpm run lint
    docs-build --check docs

# OpenNext build under workerd: the local Worker test (not `wrangler dev`).
preview:
    pnpm run preview

# OpenNext build + deploy to Workers. A push to main already does this (.github/workflows/deploy.yml).
# Refuses unless `ci` is green on main for this commit. No E2E suite yet, so no scripts/e2e-deploy.sh step.
deploy:
    scripts/ci-green.sh
    pnpm run deploy
    just smoke

# Production's /api/health must answer ok (ops-check polls the same route). SMOKE_URL overrides it.
smoke url=env_var_or_default("SMOKE_URL", "https://recipes.nag.family"):
    curl -fsS --retry 6 --retry-delay 5 --retry-all-errors "{{ url }}/api/health" | tee /dev/stderr | jq -e '.ok == true' > /dev/null
