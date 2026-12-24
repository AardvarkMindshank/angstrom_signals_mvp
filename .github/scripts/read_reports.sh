#!/usr/bin/env bash
# Copy files or folders from the "reports" branch into a folder here, downloading only those (24 Dec 2026, data review
# step 2: a plain fetch of the branch downloads all of it, about 10 GB of mostly videos).
# Usage: read_reports.sh <folder here> <path on the branch>...
# Each path keeps its full name under the folder. A path that isn't on the branch is an error (exit 3), unless
# OPTIONAL=1. The list of files stays readable afterwards: git ls-tree FETCH_HEAD <path>/
set -euo pipefail
out="$1"; shift
mkdir -p "$out"
git fetch -q --depth=1 --filter=blob:none origin reports
tree="$(git rev-parse FETCH_HEAD)"
found=()
for p in "$@"; do
  if [ -n "$(git ls-tree "$tree" "${p%/}")" ]; then found+=("${p%/}")
  elif [ "${OPTIONAL:-}" != 1 ]; then echo "Not on the reports branch: $p" >&2; exit 3; fi
done
[ "${#found[@]}" -gt 0 ] || exit 0
# All the wanted files in one request; one by one would be a round trip each. Then they are written out from a small
# list of just those files: "git archive" on this branch quietly downloads every file on it, wanted or not.
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
git ls-tree -r --full-tree "$tree" "${found[@]}" > "$tmp/files"
awk '{print $3}' "$tmp/files" | sort -u > "$tmp/wanted"
git -c fetch.negotiationAlgorithm=noop fetch -q --no-tags --no-write-fetch-head --filter=blob:none --stdin origin < "$tmp/wanted"
export GIT_INDEX_FILE="$tmp/index"
git update-index --index-info < "$tmp/files"
git checkout-index -a -f --prefix="${out%/}/"
