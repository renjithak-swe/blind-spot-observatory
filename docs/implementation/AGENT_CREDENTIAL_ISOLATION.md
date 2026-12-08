# Agent credential isolation (D-S1-6)

Written 2026-12-08 (M02-S1). Written from first principles. No credential, token, scope or credential config was read or printed to write it.

## Problem
Agent shells run as the owner's OS user, so they inherit every credential that user holds: the `gh` login, git credential helpers, SSH keys and agent, cloud CLIs, and `.env` files. The project hook `guard_git.py` blocks `git push/init/remote` and repository creation in the **Bash tool**. It is a denylist, not a sandbox (D-M00-8/9). Anything the user can do, an agent shell could in principle also do through another route.

## What the guard does not cover
- Interpreter one-liners and scripts (`python -c`, `node -e`) that call git or the GitHub API.
- Direct HTTPS to `api.github.com` with a token read from a helper, keyring or config file.
- Other credentials: SSH keys used by other hosts, cloud CLIs, package-registry tokens (`npm publish`, `uv publish`).
- Sessions started outside the repo root, where the project hooks do not load (Q-03).
- An agent editing `.claude/` itself. Owner review of diffs is the control here.

## Recommended setup (strongest first)
1. **Isolated environment for agent sessions.** Use a separate OS user, container or VM that has no push-capable credentials at all, with the repo mounted or cloned. The owner pushes from their own account (`! git push` or a separate terminal). This is the only option that removes the capability instead of filtering commands.
2. **Scoped token in the agent environment.** Where GitHub reads are needed (`gh api` for advisories, action SHAs, CI run status), give the agent a fine-grained personal access token limited to this repository, with **Contents: read**, **Actions: read** and **Metadata: read**, and nothing else. The token should be short-lived and set only in that environment, never in global git or `gh` config. Pushes then fail at GitHub, whatever command is used.
3. **Same user, no change (current state).** This relies on the hook, prompts and owner review. It is acceptable only for local work while no push-capable secret is needed, and it carries the residual risks listed above.

## Rules for agents (already binding)
Never read or print credentials. Never change the owner's credentials or global credential config. Never bypass or edit hooks to get around them. Never push. CI itself runs with `permissions: contents: read`, `persist-credentials: false` and no secrets (M02-S1).

## Limits of this write-up
Nothing here is configured automatically. The owner chooses and applies option 1 or 2. Even option 1 does not stop network egress from an agent session to other services. Egress controls belong to M02-S2B (credentials/infra).
