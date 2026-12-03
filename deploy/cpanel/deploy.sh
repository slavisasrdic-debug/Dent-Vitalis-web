#!/bin/bash
set -euo pipefail

git_binary=/usr/local/cpanel/3rdparty/bin/git
if [[ ! -x "$git_binary" ]]; then
  git_binary=$(command -v git)
fi

repository=$("$git_binary" rev-parse --show-toplevel)
cd -- "$repository"
commit=$("$git_binary" rev-parse HEAD)

if [[ $("$git_binary" symbolic-ref -q HEAD) != refs/heads/main ||
      -n $("$git_binary" status --porcelain) ]]; then
  echo 'STOP | cPanel traži čistu granu main.' >&2
  exit 1
fi

release_tree=$("$git_binary" ls-tree --name-only "$commit" -- deploy/cpanel/release)
if [[ -z "$release_tree" ]]; then
  /bin/bash ./deploy/cpanel/probe.sh "$HOME" "$commit"
  exit
fi

# Read the deploy script from the same commit, including in the sparse checkout.
manifest_checksum=$("$git_binary" show "$commit:deploy/cpanel/release/patch-manifest.json" | sha256sum)
"$git_binary" show "$commit:scripts/cpanel-zip-deploy.py" |
  python3 - --apply-git "$repository" --commit "$commit" --manifest-sha256 "${manifest_checksum%% *}"
