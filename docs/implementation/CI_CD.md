# CI/CD pipeline

Every CI step is a Make target, so `make ci-local` runs the same checks from a clean clone.

## CI (`.github/workflows/ci.yml`): every push and pull request

| Job | What it checks | Make targets |
|---|---|---|
| `checks` | workflow lint, secrets in history, vulnerable dependencies, production compose fails closed | `lint-workflows` `secret-scan` `dep-audit` `compose-check` |
| `python` | migration round-trip, API and worker tests, lint/type ratchet | `migrate-roundtrip` `test` `ratchet` |
| `web` | typecheck, build, assets, HTML-sink guard, unit and browser tests | `web-check` `check-assets` `web-security` `web-e2e` |
| `images` | CRITICAL vulnerabilities in every image, worker image imports | `image-scan` `worker-image-check` |
| `smoke` | the built API and web images boot and answer | `smoke` |
| `gate` (**CI passed**) | all of the above succeeded | — |

## Delivery (`.github/workflows/release.yml`): tag `vX.Y.Z`, or run by hand on `main`

Only a commit already on `main` is published. All of CI, then build the `api`, `worker`, `web` and `db` images, scan them, push the scanned images to
`ghcr.io/renjithak-swe/blind-spot-observatory/<name>`, print their digests and keep a CycloneDX SBOM.

**There is no deploy step.** No production environment exists, public deployment is blocked by the repo
rules, and the data terms for some sources are open (DECISION_LOG D-PC-1). A deploy job belongs here only
once a target is chosen; it should pull by digest and use `infra/docker-compose.prod.yml`.

## Updates

Dependabot (`.github/dependabot.yml`) opens weekly pull requests, a week after a release at the earliest.

## Owner actions (repository settings; not possible from a commit)

1. Branch protection on `main`: require a pull request and the **CI passed** check.
2. Environment `release`: add yourself as required reviewer, if the plan offers it (on private repositories it
   probably needs GitHub Enterprise). Without it, pushing a version tag publishes with no approval step.
3. Enable Dependabot alerts.
4. Item 1 may need a paid GitHub plan on a private repository. CodeQL and GitHub secret
   scanning need GitHub Advanced Security there, so they are not used; gitleaks covers secrets.

## Not covered

No deploy or rollback, no load test, no code-coverage report, no image signing.
The release builds its images afresh: they are scanned, but are not the very images `smoke` booted.
Dependabot's configuration can only be confirmed on GitHub (Insights → Dependency graph → Dependabot).
