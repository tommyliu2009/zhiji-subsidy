#!/usr/bin/env bash
# 智機補助王（web31.subsidyking.tw）每日自動更新
# 1) build_site.py：從補助王、補助資料庫與標案王近 90 天資料更新 AI／無人機／機器人補助與標案（含即時狀態）
# 2) update_drone_companies.py：只讀標案王本機每日決標資料，增量更新 drone_companies.json（companies.html 直接讀此檔）
# 3) predeploy_check.py 全站合規檢查，失敗即中止不推送
# 4) 有變更才一般 git commit && git push（不 force push）
set -euo pipefail
cd "$(dirname "$0")"
exec 9>/tmp/zhiji-subsidy.lock
flock -n 9 || { echo "上一次更新還在執行，略過本次"; exit 0; }
export TZ=Asia/Taipei PYTHONIOENCODING=utf-8
echo "=== 智機補助王每日更新 $(date '+%Y-%m-%d %H:%M') ==="

git pull -q --rebase --autostash origin main || echo "WARN git pull 失敗，沿用本機版本"

python3 build_site.py
python3 update_drone_companies.py

if ! python3 predeploy_check.py .; then
  echo "⛔ 合規檢查失敗，中止部署" >&2
  exit 1
fi
python3 - <<'PY'
import glob, os, sys
bad = []
for p in glob.glob("**/*", recursive=True):
    if not os.path.isfile(p) or p.startswith(".git/") or not p.endswith((".html", ".json", ".txt", ".xml", ".svg", ".js")):
        continue
    t = open(p, encoding="utf-8", errors="ignore").read().lower()
    for b in ("仁禾管理顧問", "劉靜渡", "agy", "line.me", "pdf"):
        if b in t:
            bad.append(f"{p}: {b}")
for f in ("index.html", "companies.html"):
    t = open(f, encoding="utf-8").read()
    for need in ("G-7374EDFKBH", '仁禾資訊管理<br><a href="mailto:tommyliu2009@gmail.com">tommyliu2009@gmail.com</a><br>Line 帳號: tommyliu2009', "維護：仁禾資訊管理"):
        if need not in t:
            bad.append(f"{f}: 缺少 {need}")
if bad:
    print("⛔ 合規檢查失敗：", *bad, sep="\n  ", file=sys.stderr)
    sys.exit(1)
print("全站合規檢查通過（GA4、三行廣告、維護署名、0 違規字樣）")
PY

git add -A
if git diff --cached --quiet; then
  echo "資料無變動，不需部署"
  exit 0
fi
git -c user.name="tommyliu2009" -c user.email="tommyliu2009@users.noreply.github.com" commit -qm "智機補助王每日更新 $(date '+%Y-%m-%d %H:%M')"
git push -q origin main
echo "已部署：$(git log -1 --format='%h %s')"
