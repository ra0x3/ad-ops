#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../plugin/skills"

NAME="ad-ops"
API="https://api.anthropic.com/v1/skills"
VERSION_HEADER="anthropic-version: 2026-10-21"

if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "deploy: ANTHROPIC_API_KEY is not set. Add it to the repository's Actions secrets."
  exit 1
fi

call() {
  local out status
  out=$(mktemp)
  status=$(curl -sS -o "$out" -w '%{http_code}' -H "x-api-key: ${ANTHROPIC_API_KEY}" -H "$VERSION_HEADER" "$@")
  if [ "$status" -lt 200 ] || [ "$status" -ge 300 ]; then
    echo "deploy: the API answered ${status}" >&2
    cat "$out" >&2
    exit 1
  fi
  cat "$out"
}

skill_id=""
page=""
while :; do
  body=$(call "${API}?source=custom&limit=1000${page:+&page=${page}}")
  skill_id=$(jq -r --arg n "$NAME" '[.data[] | select(.display_name == $n) | .id][0] // empty' <<<"$body")
  page=$(jq -r '.next_page // empty' <<<"$body")
  if [ -n "$skill_id" ] || [ -z "$page" ]; then
    break
  fi
done

files=()
while IFS= read -r -d '' file; do
  files+=(-F "files[]=@${file};filename=${file}")
done < <(find "$NAME" -type f -not -path '*/__pycache__/*' -not -name '.DS_Store' -print0)

if [ -n "$skill_id" ]; then
  body=$(call -X POST "${API}/${skill_id}/versions" "${files[@]}")
  echo "deploy: added version $(jq -r .id <<<"$body") to skill ${skill_id}"
else
  body=$(call -X POST "$API" -F "display_name=${NAME}" "${files[@]}")
  echo "deploy: created skill $(jq -r .id <<<"$body")"
fi
