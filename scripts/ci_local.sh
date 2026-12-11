#!/usr/bin/env bash
# Local CI-equivalent: clones the committed HEAD into a temp dir (uncommitted changes are NOT
# tested) and runs the same Makefile targets as .github/workflows/ci.yml against the disposable
# bso-test DB (make test-db-up; the Makefile refuses any non-*_test URL). Prints each step's exit code.
set -uo pipefail

repo=$(git rev-parse --show-toplevel) || exit 2
want_uv=0.13.13  # keep in step with ci.yml setup-uv `version`
want_node=$(cat "$repo/.nvmrc")
have_node=$(node --version 2>/dev/null)
have_uv=$(uv --version 2>/dev/null | awk '{print $2}')
if [ "$have_node" != "v$want_node" ]; then
  echo "ci_local: node $have_node != v$want_node (.nvmrc); run: nvm use" >&2; exit 2
fi
if [ "$have_uv" != "$want_uv" ]; then
  echo "ci_local: uv $have_uv != $want_uv" >&2; exit 2
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/bso-ci.XXXXXX")
trap 'rm -rf "$work"' EXIT
git clone --quiet --no-local "$repo" "$work/src" || exit 2
cd "$work/src" || exit 2
echo "ci_local: clean clone of $(git rev-parse --short HEAD) in $work/src"

fails=0
step() {
  echo "::: $*"
  "$@"
  local rc=$?
  echo "::: exit $rc  <- $*"
  [ "$rc" -eq 0 ] || fails=$((fails + 1))
}

step uv sync --locked --all-packages --all-extras
step make test-db-down
step make test-db-up
step make migrate-roundtrip
step make test
step make ratchet
step make lint-workflows
step make secret-scan
step make dep-audit
step make compose-check
step make worker-image-check
step make image-scan
step make smoke
step make web-check
step make check-assets
step make web-security
step make web-e2e
step git status --porcelain --untracked-files=no  # lockfiles and tracked files unchanged by the run
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "ci_local: FAIL, the run modified tracked files" >&2; fails=$((fails + 1))
fi

echo "ci_local: $fails failed step(s)"
[ "$fails" -eq 0 ]
