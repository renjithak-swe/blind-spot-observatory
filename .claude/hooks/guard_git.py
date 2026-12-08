"""PreToolUse guard (D-06): block git push/init, remote changes and GitHub repo creation by the agent.

Bash: denylist over normalised, per-command token streams. Edit/Write/NotebookEdit: no writes inside .git/
(a pushing alias in .git/config would otherwise bypass the Bash check).
The owner runs approved operations directly (`! git push` in Claude Code bypasses hooks).
Defence in depth, not a sandbox: an interpreter one-liner (python -c "os.system(...)") can still evade it,
and the agent must never try. Fails closed: any error blocks (exit 2).
Run `python3 .claude/hooks/guard_git.py --self-test` to check the patterns.
"""
import codecs
import json
import re
import sys

_ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'")  # bash $'..' quoting, e.g. $'\x70ush'
_JOIN = re.compile(r"""['"\\]""")  # quotes/backslashes join word fragments: pu""sh, p\ush -> push
_SPACE = re.compile(r"\$\{?IFS\}?|\$\(|[`()]")
_SEGMENTS = re.compile(r"&&|\|\||[;&|\n]")
_SPLIT = re.compile(r"[\s{}<>]+")


def _normalise(cmd: str) -> list[list[str]]:
    cmd = _ANSI_C.sub(lambda m: codecs.decode(m.group(1), "unicode_escape"), cmd)
    cmd = _SPACE.sub(" ", _JOIN.sub("", cmd))
    segs = []
    for seg in _SEGMENTS.split(cmd):
        toks = [t.rsplit("/", 1)[-1] for t in _SPLIT.split(seg) if t]
        if toks:
            segs.append(toks)
    return segs


def _git_reason(rest: list[str]) -> str | None:
    low = [t.lower() for t in rest]
    if "push" in low and "stash" not in low[: low.index("push")]:
        return "D-06: git push needs explicit owner approval. Ask the owner to run it with `! git push`."
    if "send-pack" in low or any(re.search(r"alias\..*=.*(push|send-pack)", t) for t in low):
        return "D-06: git push needs explicit owner approval."
    if "init" in low and low.index("init") == 0:
        return "D-06: git init needs explicit owner approval. Ask the owner to run it."
    if "remote" in low and {"add", "set-url", "rename"} & set(low):
        return "D-06: creating or changing a git remote needs owner approval."
    if "--get" not in low and any(re.match(r"remote\..+\.(push)?url$", t) for t in low):
        return "D-06: changing a git remote URL needs owner approval."
    return None


def _gh_reason(rest: list[str]) -> str | None:
    low = [t.lower() for t in rest]
    if "repo" in low and {"create", "fork"} & set(low):
        return "D-06: creating a GitHub repository needs owner approval."
    if "api" in low:
        if any("createrepository" in t or "forkrepository" in t for t in low):
            return "D-06: creating a GitHub repository needs owner approval."
        # tokens are lower-cased, so "-f" also covers -F; any field flag makes gh api default to POST
        writes = any(t in ("post", "-xpost", "--method=post", "--field", "--raw-field") or
                     t.startswith(("-f", "--field=", "--raw-field=")) for t in low)
        if writes and any(t.endswith("repos") or "/repos" in t and t.count("/") <= 2 for t in low):
            return "D-06: creating repositories through the GitHub API needs owner approval."
    return None


def reason_for(cmd: str) -> str | None:
    for toks in _normalise(cmd):
        if any(t in ("git-push", "git-init", "git-send-pack") or t.startswith("git-remote") for t in toks):
            return "D-06: git push/init/remote needs explicit owner approval. Ask the owner to run it."
        for i, t in enumerate(toks):
            # a $variable may hold "git" (g=git; $g push), so treat it like git
            if t == "git" or t.startswith("$"):
                r = _git_reason(toks[i + 1:])
                if r:
                    return r
            if t == "gh":
                r = _gh_reason(toks[i + 1:])
                if r:
                    return r
    return None


def path_reason(path: str) -> str | None:
    p = path.replace("\\", "/")
    if "/.git/" in p or p.startswith(".git/") or p.endswith("/.git"):
        return "D-06: the agent may not write inside .git/ (config aliases, hooks or remotes could bypass the push guard)."
    return None


def _self_test() -> None:
    blocked = ["git push", "git push origin main", "git -C /x push", "git --no-pager push -f", "cd a && git push",
               "git init", "git remote add origin u", "git remote set-url origin u", "gh repo create x", "git  push",
               "git -P push", "git --git-dir /x push", '"git" push', 'git "push"', "`echo git` push",
               "$(echo git) push", "git${IFS}push", "git -c alias.p=push p", "/usr/lib/git-core/git-push origin",
               "sh -c 'git push'", "env git push", "/usr/bin/git push", "git status\ngit push",
               "gh api -X POST user/repos", "gh api --method POST /orgs/o/repos", "git config remote.origin.url u",
               'git pu""sh', "git p\\ush", "git $'\\x70ush'", "g=git; $g push", "git send-pack origin main",
               "gh api --method=POST user/repos", "gh api user/repos -f name=x",
               "gh api graphql -f query='mutation{createRepository(input:{name:\"x\"}){clientMutationId}}'",
               "git config remote.origin.URL u", "sh -c 'git status; git push'",
               "git commit -m 'push later'"]  # last one: accepted false positive
    allowed = ["git status", "git log --oneline", "git diff --stat", "git remote -v", "ls", "echo git", "git add docs",
               "gh run list", "gh api repos/o/r/actions/runs", "git stash push -m wip", "git status && ls init",
               "git log; npm init", "git status; uv run alembic init", "git config --get remote.origin.url",
               "gh pr view 3; echo repo create", "git submodule update --init"]
    for c in blocked:
        assert reason_for(c), f"should block: {c}"
    for c in allowed:
        assert not reason_for(c), f"should allow: {c}"
    assert path_reason("/r/.git/config") and path_reason(".git/hooks/pre-push") and not path_reason("/r/docs/a.md")
    print(f"guard_git self-test ok ({len(blocked)} blocked, {len(allowed)} allowed)")


def main() -> None:
    try:
        data = json.load(sys.stdin)
        tool_input = data["tool_input"]
        if data.get("tool_name") in ("Edit", "Write", "NotebookEdit", "MultiEdit"):
            path = tool_input.get("file_path") or tool_input.get("notebook_path")
            if not isinstance(path, str):
                raise TypeError("file path is not a string")
            reason = path_reason(path)
        else:
            cmd = tool_input.get("command", "")
            if not isinstance(cmd, str):
                raise TypeError("command is not a string")
            reason = reason_for(cmd)
    except Exception as exc:  # fail closed: a guard that cannot check its input must not allow the action
        print(f"guard_git: cannot check hook input ({exc}); blocking.", file=sys.stderr)
        sys.exit(2)
    if reason:
        print(reason, file=sys.stderr)
        sys.exit(2)  # exit 2 = block the tool call; stderr is shown to Claude


if __name__ == "__main__":
    _self_test() if "--self-test" in sys.argv else main()
