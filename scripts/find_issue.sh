#!/usr/bin/env bash
# 날짜에 해당하는 미리보기 이슈 번호 (없으면 빈 줄)
set -euo pipefail
gh issue list --label preview --state all --limit 100 --json number,body \
  --jq ".[] | select(.body | contains(\"<!-- date:$1 -->\")) | .number" | head -1
