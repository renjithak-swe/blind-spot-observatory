# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` (local, **not pushed**) · **Active:** M02-S1A done locally → **next slice awaiting owner go** (M03-S0 honest area preview, per the slice plan)

## M02-S1A result
- Commits `64cbd36` (implementation) and `e918d98` (judge fixes), plus a docs commit (see `git log`).
- C5 fixed: the popup is built from text nodes (`InvestigationMap.tsx`), and the duplicate-popup handler bug is fixed.
- Thumbnail policy (`thumbnailPolicy.ts`): only Earth Search's S3 host is allowed. Copernicus is disabled (its URL redirects), so the comparison studio shows "Thumbnail unavailable" for every scene. Residual risks: [M02-S1A_SECURITY_NOTES.md](M02-S1A_SECURITY_NOTES.md).
- Guards in CI: `make web-security` (AST sink guard, 20 self-test cases, plus 5 `node --test` policy tests) and `make web-e2e` (9 Playwright tests on the real map popup and both thumbnail screens). Every test was shown to fail against the vulnerable code.
- `make ci-local` on a clean clone of `e918d98`: exit 0. Judge (Opus): 0 blocker, 0 major, 4 minor, all fixed.

## Pending (owner-recorded)
- Remote GitHub Actions run for S1 + S1A, and actionlint. Do not claim remote CI green. After the owner pushes, record the run URL and result.
- The approval message (D-S1A-1) was cut off mid section 4. Ask the owner whether sections after it exist.
- Before any public push or visibility change: run the D-S1-5 review (imagery, fonts, licences, personal data).

## Next action
Wait for the owner's go on the next slice (M03-S0 honest area preview: `city-thumbnail.jpg` / H7). Then plan it, get approval and implement in a repo-root session. Run `nvm use` before `make ci-local`. Browser tests need `npx playwright install chromium` once per machine.

## Still untracked (deliberately)
`apps/web/public/city-thumbnail.jpg` (Q-14/H7), screenshots, `.agents/`, `.impeccable/`, `challenge/`, `docs/fellowship-research/`, `skills-lock.json`, `.claude/` extras.
