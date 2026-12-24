#!/usr/bin/env bash
# Copy files into a folder on the "reports" branch and push it.
# Usage: save_to_reports.sh <folder on the branch> <file or folder>...
# The reports branch is public. It only holds results, never app code, and since 25 Dec 2026 never raw prices: those go
# to the private store (docs/design/private_files.md), and this refuses them. It can run several times in one job.
# 24 Dec 2026 (data review, step 2): the branch holds about 10 GB, mostly videos, and saving one small file used to
# download and unpack all of it. Now only its list of files is read (--filter=blob:none); the new files are added to
# that list and pushed. Nothing already on the branch is downloaded, changed or removed.
set -euo pipefail
dest="${1%/}"; shift
export GIT_AUTHOR_NAME="github-actions[bot]" GIT_COMMITTER_NAME="github-actions[bot]"
export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# The files to add, as "mode id 0<TAB>path on the branch". Laid out as cp -r would: a folder keeps its name, "folder/." doesn't.
: > "$tmp/add"
for item in "$@"; do
  [ -e "$item" ] || continue
  case "$item" in */.) root="${item%/.}"; under="$dest" ;; *) root="${item%/}"; under="$dest/$(basename "$item")" ;; esac
  if [ -f "$root" ]; then
    printf '100644 %s 0\t%s\n' "$(git hash-object -w --no-filters "$root")" "$under" >> "$tmp/add"
  else
    (cd "$root" && find . -type f -not -path './.git/*' | sed 's#^\./##' | sort) | while IFS= read -r f; do
      printf '100644 %s 0\t%s\n' "$(git hash-object -w --no-filters "$root/$f")" "$under/$f"
    done >> "$tmp/add"
  fi
done
if [ ! -s "$tmp/add" ]; then echo "Nothing new to save."; exit 0; fi
cut -f2 "$tmp/add" > "$tmp/names"      # a file, not a pipe: with pipefail a long list once slipped through
if grep -m3 -E '^(data/(prices|markets|cycle_finder|crash_playbook)|research_prices/.*/1[dh]/|(equity|crypto)-universe/)|(^|/)(\^?IRX\.csv|soundings_(equity_)?grid\.json)' "$tmp/names" >&2; then
  echo "Refused: raw prices must not be published (docs/design/private_files.md)" >&2; exit 4
fi

export GIT_INDEX_FILE="$tmp/index"
for attempt in 1 2 3 4 5 6 7 8; do
  rm -f "$GIT_INDEX_FILE"
  parent=()
  # ls-remote's answer 2 means the branch isn't there yet; anything else that fails must stop, never start a new branch
  code=0; git ls-remote --exit-code --heads origin reports > /dev/null || code=$?
  if [ "$code" = 0 ]; then
    git fetch -q --depth=1 --filter=blob:none origin reports
    base="$(git rev-parse FETCH_HEAD)"
    git read-tree "$base"
    parent=(-p "$base")
  elif [ "$code" != 2 ]; then
    echo "The reports branch could not be read." >&2; exit 1
  fi
  git update-index --index-info < "$tmp/add"
  tree="$(git write-tree --missing-ok)"
  # Nothing on the branch may be lost (a file saved where a folder is would remove the folder), and every file must be in
  # (git skips a path it doesn't like without failing).
  if [ "$code" = 0 ] && [ -n "$(git diff-tree -r --name-only --diff-filter=D "$base" "$tree")" ]; then
    echo "Not saved: this would remove files already on the reports branch." >&2; exit 1
  fi
  cut -f2- "$tmp/add" | sort -u > "$tmp/want"
  git -c core.quotePath=off ls-files | sort -u > "$tmp/have"
  if [ -n "$(comm -23 "$tmp/want" "$tmp/have")" ]; then echo "Not saved: some files have names git refuses." >&2; exit 1; fi
  if [ "$code" = 0 ] && [ "$tree" = "$(git rev-parse "$base^{tree}")" ]; then echo "Nothing new to save."; exit 0; fi
  commit="$(git commit-tree "$tree" "${parent[@]}" -m "Results: $dest")"
  if git push -q origin "$commit:refs/heads/reports"; then echo "Saved to reports/$dest"; exit 0; fi
  sleep $((attempt * 2 + RANDOM % 5))                 # another job saved in between: start again on top of it
done
echo "Could not push the results." >&2
exit 1
