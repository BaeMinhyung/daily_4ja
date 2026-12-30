#!/usr/bin/env bash
# 변경 사항을 커밋하고 push (다른 작업과 겹치면 rebase 후 재시도)
set -euo pipefail
MSG="$1"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
for p in data cards captions posted; do [ -e "$p" ] && git add -A "$p"; done  # 없는 폴더가 있어도 나머지는 저장
git diff --cached --quiet && { echo "변경 없음"; exit 0; }
git commit -m "$MSG"
for i in 1 2 3 4; do
  git pull --rebase -q origin "${GITHUB_REF_NAME:-main}" && git push origin "HEAD:${GITHUB_REF_NAME:-main}" && exit 0
  sleep $((i * 5))
done
exit 1
