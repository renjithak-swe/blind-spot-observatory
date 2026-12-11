#!/usr/bin/env bash
# Runs a pinned CI tool: scripts/ci_tool.sh <actionlint|zizmor|gitleaks> [args...]
# The release archive is checked against its pinned sha256 on every run (same rule as image_scan.py).
set -euo pipefail
tool=$1
shift
case $tool in
  actionlint)
    url=https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz
    sha=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 ;;
  zizmor)
    url=https://github.com/zizmorcore/zizmor/releases/download/v1.33.1/zizmor-x86_64-unknown-linux-gnu.tar.gz
    sha=3e6a301c7a820a2501915f5a9de8c0486da82bdec7965f068477538a98743d43 ;;
  gitleaks)
    url=https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
    sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
  *) echo "ci_tool: unknown tool $tool" >&2; exit 2 ;;
esac
cache=${XDG_CACHE_HOME:-$HOME/.cache}/bso-tools
archive=$cache/${url##*/}
mkdir -p "$cache"
[ -f "$archive" ] || { curl -fsSL -o "$archive.part" "$url" && mv "$archive.part" "$archive"; }
echo "$sha  $archive" | sha256sum -c --status || { rm -f "$archive"; echo "ci_tool: $tool checksum mismatch" >&2; exit 2; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tar -xzf "$archive" -C "$work"
"$(find "$work" -type f -name "$tool" | head -1)" "$@"
