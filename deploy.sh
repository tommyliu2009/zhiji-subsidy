#!/usr/bin/env bash
# 智機補助王（web31.subsidyking.tw）部署：重產網站 → 合規防呆 → 一般 git push（嚴禁 force push）
set -euo pipefail
cd "$(dirname "$0")"
python3 build_site.py
python3 predeploy_check.py . || { echo "⛔ 部署前防呆檢查失敗，中止部署" >&2; exit 1; }
git add -A
if git diff --cached --quiet; then
  echo "沒有變動，不提交"
  exit 0
fi
git -c user.name="${GIT_NAME:-tommyliu2009}" -c user.email="${GIT_EMAIL:-tommyliu2009@users.noreply.github.com}" \
  commit -qm "智機補助王更新 $(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M')"
git pull -q --rebase --autostash origin main || true
git push origin main
echo "已部署：$(git log -1 --format='%h %s')"
