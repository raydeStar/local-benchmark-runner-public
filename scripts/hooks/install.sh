#!/bin/sh
# Install the repository hooks into .git/hooks.
#
# Uses core.hooksPath so the hooks stay version-controlled and work in linked
# worktrees, where .git is a file rather than a directory.

set -e

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

git config core.hooksPath scripts/hooks
chmod +x scripts/hooks/pre-commit 2>/dev/null || true

echo "core.hooksPath -> scripts/hooks"
echo "installed: pre-commit (sealed-bank path + canary content guard)"

if [ ! -f .canary-registry ]; then
    echo
    echo "NOTE: .canary-registry is missing, so canary content checking is inactive."
    echo "In the PRIVATE tree, generate it with:"
    echo "    benchrun release write-canary-registry"
fi
