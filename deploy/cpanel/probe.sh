#!/bin/bash
set -euo pipefail
umask 077

account_directory=${1:-$HOME}
commit=${2:-}
releases="$account_directory/releases"
probe_directory="$releases/git-deploy-probe"

[[ -d "$releases" && ! -L "$releases" ]]
[[ ! -L "$probe_directory" ]]
mkdir -p -m 700 -- "$probe_directory"

receipt=$(mktemp "$probe_directory/.rezultat.XXXXXX")
trap 'rm -f -- "$receipt"' EXIT
printf 'PROBA OK | %s | DentVitalis Git deploy | %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$commit" > "$receipt"
mv -fT -- "$receipt" "$probe_directory/rezultat.txt"
cat -- "$probe_directory/rezultat.txt"
