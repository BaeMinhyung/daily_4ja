#!/usr/bin/env bash
# 미리보기 이슈를 만들거나(없으면) 내용을 새로 고친다(있으면).
# 사용법: scripts/preview_issue.sh 2027-01-10 [댓글로 남길 말]
# 필요: GH_TOKEN, GITHUB_REPOSITORY, (선택) GITHUB_REF_NAME
set -euo pipefail
DATE="$1"; NOTE="${2:-}"
BASE="https://raw.githubusercontent.com/${GITHUB_REPOSITORY}/${GITHUB_REF_NAME:-main}"
SHA="$(git rev-parse HEAD)"

gh label create preview --color FBCA04 --description "게시 전 미리보기" 2>/dev/null || true
gh label create skip --color B60205 --description "이 날은 게시하지 않음" 2>/dev/null || true

TITLE="$(python -m daily4ja.preview "$DATE" "$BASE" --title)"
python -m daily4ja.preview "$DATE" "$BASE" "$SHA" > /tmp/preview_body.md

NUM="$(scripts/find_issue.sh "$DATE")"
if [ -z "$NUM" ]; then
  gh issue create --title "$TITLE" --body-file /tmp/preview_body.md --label preview
else
  gh issue edit "$NUM" --title "$TITLE" --body-file /tmp/preview_body.md
  [ -n "$NOTE" ] && gh issue comment "$NUM" --body "$NOTE"
fi
