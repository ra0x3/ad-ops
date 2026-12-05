#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

fail=0
scan() {
  local label="$1" pattern="$2"
  local hits
  hits=$(git ls-files -co --exclude-standard -z | xargs -0 grep -nIE -e "$pattern" -- 2>/dev/null | grep -v '^ci/leak-check.sh:' || true)
  if [ -n "$hits" ]; then
    echo "leak-check: $label"
    echo "$hits" | cut -c1-160
    fail=1
  fi
}

scan "an account or object identifier (9 or more digits) is present" '[0-9]{9,}'
scan "a Meta ad account identifier is present" 'act_[0-9]+'
scan "a private key is present" 'BEGIN [A-Z ]*PRIVATE KEY'
scan "a token is present" '(EAA[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{10,})'
scan "an email address is present" '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[a-z]{2,}'
scan "an env assignment with a value is present" '^(export )?[A-Z][A-Z0-9_]*(TOKEN|SECRET|KEY)=[^[:space:]]{8,}'

if [ "$fail" -ne 0 ]; then
  echo "leak-check: failed. Remove each match, or the release publishes it."
  exit 1
fi
echo "leak-check: passed"
