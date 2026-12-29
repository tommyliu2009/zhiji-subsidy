#!/usr/bin/env python3
"""智機補助王部署前防呆：公開輸出不得含舊公司名、個人姓名、內部審核標記、爬蟲代碼或 LINE 連結；
首頁必須有 GA4 G-7374EDFKBH 與仁禾三行純文字廣告，且 CNAME 正確。結束碼 1＝阻擋部署。"""
import glob, json, os, re, sys
d = sys.argv[1] if len(sys.argv) > 1 else "."
errs = []
BAN = ["仁禾管理顧問", "劉靜渡", "agy 審核", "審核（", "line.me", "LINE 官方帳號", "盒子無法開原頁驗證"]
CODES = ["sme2", "moc_grants", "khcc5600", "nstc_humlist", "mohw7283", "taitung_bds", "taitung_cul", "moeaea"]
URL = re.compile(r"https?://[^\s\"'<>）)]+")
files = [p for p in glob.glob(os.path.join(d, "**", "*"), recursive=True)
         if os.path.isfile(p) and p.endswith((".html", ".js", ".json", ".txt", ".xml"))
         and "/.git/" not in p and ".bak" not in os.path.basename(p) and not os.path.basename(p).startswith(".shot")]
for p in files:
    t = open(p, encoding="utf-8", errors="ignore").read()
    rel = os.path.relpath(p, d)
    for b in BAN:
        if b in t:
            errs.append(f"{rel}: 含「{b}」x{t.count(b)}")
    t2 = URL.sub(" ", t)
    for c in CODES:
        if re.search(r"(?<![A-Za-z0-9_])" + c + r"(?![A-Za-z0-9_])", t2):
            errs.append(f"{rel}: 含爬蟲代碼「{c}」")
    if "<\\/script>" in t:
        errs.append(f"{rel}: script 結尾標籤被跳脫")
idx = open(os.path.join(d, "index.html"), encoding="utf-8").read()
if "G-7374EDFKBH" not in idx:
    errs.append("index.html: 缺少 GA4 G-7374EDFKBH")
if '仁禾資訊管理<br><a href="mailto:tommyliu2009@gmail.com">tommyliu2009@gmail.com</a><br>Line 帳號: tommyliu2009' not in idx:
    errs.append("index.html: 缺少仁禾三行純文字廣告")
if "維護：仁禾資訊管理" not in idx:
    errs.append("index.html: 缺少「維護：仁禾資訊管理」")
if open(os.path.join(d, "CNAME"), encoding="utf-8").read().strip() != "web31.subsidyking.tw":
    errs.append("CNAME 不是 web31.subsidyking.tw")
for f in ("robots.txt", "sitemap.xml", "llms.txt", "data.json"):
    if not os.path.exists(os.path.join(d, f)):
        errs.append(f"缺少 {f}")
data = json.load(open(os.path.join(d, "data.json"), encoding="utf-8"))
for x in data["items"]:
    if not x.get("url", "").startswith("http"):
        errs.append(f"{x['id']} 缺少官方連結")
    if not x.get("tags"):
        errs.append(f"{x['id']} 缺少主題標籤")
if errs:
    print("⛔ 部署前防呆檢查失敗，阻擋部署：", file=sys.stderr)
    for e in errs[:40]:
        print("  " + e, file=sys.stderr)
    sys.exit(1)
print(f"部署前防呆檢查通過：{len(files)} 個公開檔案，{len(data['items'])} 筆資料")
