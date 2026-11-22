#!/usr/bin/env bash
# make merge-ff BRANCH=<name> [EXPECT=<sha>]: fast-forward main to the tip of BRANCH. Refuses
# anything that is not a fast-forward. With EXPECT (a full 40-hex commit SHA) it also refuses
# unless the branch tip is exactly EXPECT, and moves main to exactly that commit: the merge queue
# passes the SHA it gated, so a commit added to the branch after the gate never lands. The only sanctioned way to move main (spec 00c, Grill Decision 6); the 00d
# merge queue reuses it after `make check`. Runs in the current clone or worktree.
#   * main checked out nowhere: atomic `git update-ref` (old value checked); no worktree is touched,
#     so the caller's uncommitted and untracked files stay as they are.
#   * main checked out in some worktree (here or elsewhere): `git merge --ff-only` there, which
#     refuses if local changes to tracked files would be overwritten; other changes survive.
# BRANCH and EXPECT come from the environment (make exports command-line variables), never from the recipe
# text, so a hostile value cannot inject shell.
set -euo pipefail

MAIN=main
die() { echo "merge-ff: $*" >&2; exit 1; }

BRANCH="${BRANCH:-}"
[ -n "$BRANCH" ] || die "BRANCH is required: make merge-ff BRANCH=<branch-name>"
git check-ref-format --branch "$BRANCH" >/dev/null 2>&1 || die "BRANCH '$BRANCH' is not a valid branch name"
[ "$BRANCH" != "$MAIN" ] || die "BRANCH must be a task branch, not $MAIN"

EXPECT="${EXPECT:-}"
if [ -n "$EXPECT" ]; then
  [[ "$EXPECT" =~ ^[0-9a-f]{40}$ ]] || die "EXPECT '$EXPECT' is not a full 40-hex commit SHA"
fi

new=$(git rev-parse -q --verify "refs/heads/$BRANCH^{commit}") || die "no local branch '$BRANCH'"
if [ -n "$EXPECT" ] && [ "$new" != "$EXPECT" ]; then
  die "$BRANCH is at ${new:0:12}, not EXPECT ${EXPECT:0:12} (it moved after the gate?); $MAIN not moved"
fi
old=$(git rev-parse -q --verify "refs/heads/$MAIN^{commit}") || die "no local branch '$MAIN'"

if [ "$old" = "$new" ]; then
  echo "merge-ff: $MAIN is already at $BRANCH (${new:0:12})"
  exit 0
fi
git merge-base --is-ancestor "$old" "$new" ||
  die "not a fast-forward: $MAIN (${old:0:12}) is not an ancestor of $BRANCH (${new:0:12}); rebase $BRANCH onto $MAIN first"

# Worktree (if any) that has main checked out.
main_wt=$(git worktree list --porcelain | awk -v ref="refs/heads/$MAIN" '
  /^worktree / { wt = substr($0, 10) }
  $0 == "branch " ref { print wt; exit }')

if [ -n "$main_wt" ]; then
  git -C "$main_wt" merge --ff-only --quiet "$new" ||
    die "fast-forward in $main_wt failed (local changes there would be overwritten?); $MAIN not moved"
else
  git update-ref -m "merge-ff: $BRANCH" "refs/heads/$MAIN" "$new" "$old"
fi
echo "merge-ff: $MAIN ${old:0:12} -> ${new:0:12} ($BRANCH)"
