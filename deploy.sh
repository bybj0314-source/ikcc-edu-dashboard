#!/usr/bin/env bash
# GitHub 저장소 생성 후 푸시 + GitHub Pages 활성화 (저장소가 이미 있어야 함)
# 사용: bash deploy.sh            (기본: bybj0314-source/ikcc-edu-dashboard)
#       REPO=아이디/저장소명 bash deploy.sh
set -euo pipefail

REPO="${REPO:-bybj0314-source/ikcc-edu-dashboard}"
OWNER="${REPO%%/*}"
NAME="${REPO##*/}"
cd "$(dirname "$0")"

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  git init -q
  git branch -M main
fi
git add -A
git commit -m "교육프로그램 실적 대시보드 배포" >/dev/null 2>&1 || true

if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "https://github.com/${REPO}.git"
fi

echo "▶ 푸시: ${REPO} (main)"
git push -u origin main

echo "▶ GitHub Pages 활성화"
if ! gh api -X POST "repos/${REPO}/pages" -f 'source[branch]=main' -f 'source[path]=/' >/dev/null 2>&1; then
  gh api -X PUT "repos/${REPO}/pages" -f 'source[branch]=main' -f 'source[path]=/' >/dev/null
fi

echo "▶ 빌드 상태 확인"
for i in $(seq 1 20); do
  STATUS="$(gh api "repos/${REPO}/pages" --jq '.status' 2>/dev/null || echo unknown)"
  echo "  - ${STATUS}"
  [ "$STATUS" = "built" ] && break
  sleep 6
done

URL="$(gh api "repos/${REPO}/pages" --jq '.html_url' 2>/dev/null || echo "https://${OWNER}.github.io/${NAME}/")"
echo "✅ 배포 주소: ${URL}"
