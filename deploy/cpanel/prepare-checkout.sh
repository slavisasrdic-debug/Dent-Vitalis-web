#!/bin/bash
set -euo pipefail
umask 077

account_directory=${1:-$HOME}
repository="$account_directory/repositories/dentvitalis-deploy"
remote_url='https://github.com/slavisasrdic-debug/Dent-Vitalis-web.git'
git_binary=/usr/local/cpanel/3rdparty/bin/git
if [[ ! -x "$git_binary" ]]; then
  git_binary=$(command -v git)
fi

if [[ ! -d "$repository/.git" || -L "$repository" || -L "$repository/.git" ]]; then
  echo 'Najprije stvori prazan repozitorij DentVitalis Deploy u cPanelu.' >&2
  exit 1
fi

cd -- "$repository"
exec 9>.git/dentvitalis-prepare.lock
if ! flock -n 9; then
  exit 0
fi

if [[ -n "$("$git_binary" status --porcelain)" ]]; then
  echo 'Repozitorij ima lokalne izmjene. Povezivanje je zaustavljeno.' >&2
  exit 1
fi

if "$git_binary" remote get-url origin >/dev/null 2>&1; then
  if [[ "$("$git_binary" remote get-url origin)" != "$remote_url" ]]; then
    echo 'Repozitorij je već povezan s drugim izvorom.' >&2
    exit 1
  fi
else
  "$git_binary" remote add origin "$remote_url"
fi

if "$git_binary" rev-parse --verify HEAD >/dev/null 2>&1; then
  [[ -f .cpanel.yml && -f deploy/cpanel/probe.sh ]]
  exit 0
fi

export GIT_LFS_SKIP_SMUDGE=1
"$git_binary" config remote.origin.promisor true
"$git_binary" config remote.origin.partialclonefilter blob:none
"$git_binary" sparse-checkout set --no-cone '/.cpanel.yml' '/deploy/cpanel/'
"$git_binary" fetch --no-tags --depth=1 --filter=blob:none origin \
  refs/heads/main:refs/remotes/origin/main
"$git_binary" checkout -b main --track origin/main
[[ -f .cpanel.yml && -f deploy/cpanel/probe.sh ]]
echo 'GITHUB POVEZAN | otvori Manage → Pull or Deploy'
