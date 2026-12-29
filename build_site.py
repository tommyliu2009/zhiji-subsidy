#!/usr/bin/env python3
"""智機補助王｜AI・無人機・機器人政府補助與標案網 產生器
從上游資料重產整個網站：
  補助：/workspace/butzwang/data.json（補助王）、/workspace/subsidy/補助資料庫_full.csv（交叉比對）
  標案：/workspace/shared-data/tender_cases_90d.json（標案王產出的近 90 天標案）
  補充：supplement.json（本機未收錄、已對照官方公告頁核實的無人機／機器人補助）
輸出：index.html、data.json、robots.txt、sitemap.xml、llms.txt、favicon.svg、CNAME、.nojekyll
用法：python3 build_site.py
"""
import csv, datetime, html, json, os, re, unicodedata
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = "web31.subsidyking.tw"
BASE = f"https://{HOST}/"
SITE = "智機補助王｜AI・無人機・機器人政府補助與標案網"
SHORT = "智機補助王"
GA = "G-7374EDFKBH"
TODAY = datetime.datetime.now(ZoneInfo("Asia/Taipei")).date()
NOW = datetime.datetime.now(ZoneInfo("Asia/Taipei"))

SUB_JSON = "/workspace/butzwang/data.json"
SUB_CSV = "/workspace/subsidy/補助資料庫_full.csv"
TENDER = "/workspace/shared-data/tender_cases_90d.json"
TENDER_SINCE = 20261115  # 收錄此日（含）之後公告的相關標案；仍在截止日前的一律收錄

# 主題判斷：英文縮寫用詞邊界，避免 AI 誤配 mail、domain、Taiwan 等
PAT = {
    "AI": re.compile(r"(?<![A-Za-z])AI(?![A-Za-z])|AIoT|人工智慧|生成式AI|智慧製造|智慧雨林|智慧商業|機器學習|大型語言模型|智慧服務代理人"),
    "無人機": re.compile(r"無人機|無人載具|無人飛行|無人航空|(?<![A-Za-z])UAV(?![A-Za-z])|(?<![A-Za-z])UAS(?![A-Za-z])|遙控無人|無人船"),
    "機器人": re.compile(r"機器人|機械手臂|(?<![A-Za-z])AMR(?![A-Za-z])|(?<![A-Za-z])AGV(?![A-Za-z])"),
}
def tags_of(text):
    return [k for k, p in PAT.items() if p.search(text or "")]

# 補助王現行資料中，經人工檢視確認與三大主題直接相關的項目（排除只在附註順帶提到、或主題不相干者）
SUB_INCLUDE = {
    13: ["AI"], 20: ["AI"], 25: ["AI", "無人機"], 26: ["AI"], 37: ["AI"], 38: ["AI"], 40: ["AI"],
    44: ["AI"], 72: ["AI"], 88: ["AI"],
    805: ["無人機"], 1154: ["無人機"], 1891: ["機器人"],
    384: ["AI"], 1836: ["AI"], 1930: ["AI"],
    48682: ["AI"], 48688: ["AI"], 48718: ["AI"], 48721: ["AI"], 48729: ["AI"], 48772: ["AI"],
    48815: ["AI"], 48816: ["AI"], 48817: ["AI"], 48818: ["AI"],
}
REG_IDS = {805, 1154, 1891, 384, 1836, 1930}  # 法規依據類：常態性規定，實際受理依主管機關公告

BAN = ["agy 審核", "審核（", "仁禾管理顧問", "劉靜渡", "line.me", "LINE 官方帳號"]

def roc(iso):
    if not iso or not re.match(r"\d{4}-\d{2}-\d{2}$", iso):
        return ""
    y, m, d = map(int, iso.split("-"))
    return f"{y-1911}/{m}/{d}"

def clean(s):
    s = (s or "").strip()
    # 相容漢字（如 U+F937）轉為標準字形，括號與全形標點維持原樣
    s = "".join(unicodedata.normalize("NFKC", c) if "\uf900" <= c <= "\ufaff" else c for c in s)
    for b in BAN:
        if b in s:
            s = s.replace(b, "")
    return re.sub(r"\s+", " ", s)

def load_subsidies():
    d = json.load(open(SUB_JSON, encoding="utf-8"))
    items = {x["id"]: x for x in d["items"]}
    csv_names = set()
    with open(SUB_CSV, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("資料類型") == "現行":
                csv_names.add(r["補助名稱"].strip())
    out = []
    for i, tags in SUB_INCLUDE.items():
        x = items.get(i)
        if not x:
            print(f"WARN 補助王資料已無編號 {i}，略過")
            continue
        if x["name"].strip() not in csv_names:
            print(f"WARN 編號 {i} 不在 CSV 現行資料中")
        # 再次以關鍵詞確認主題（名稱＋摘要＋對象）
        auto = tags_of(" ".join(str(x.get(k) or "") for k in ("name", "summary", "target")))
        tags = [t for t in tags if t in auto] or tags
        status = x.get("status") or ""
        dl = x.get("deadline") or ""
        if status == "開放中" and dl and dl < TODAY.isoformat():
            status = "已截止"
        if status not in ("開放中", "即將開放", "已截止", "常態性/依公告"):
            status = "常態性/依公告"
        if i in REG_IDS:
            status = "常態性/依公告"
        out.append({
            "id": f"s{i}", "kind": "政府補助", "name": clean(x["name"]), "org": clean(x.get("org")),
            "region": x.get("region") or "全國", "tags": tags, "status": status,
            "deadline": dl, "deadlineText": roc(dl) if dl else clean(x.get("deadlineText")) or "依公告",
            "amount": "", "summary": clean(x.get("summary")), "target": clean(x.get("target")),
            "url": x.get("url") or "", "updated": x.get("updated") or "",
            "basis": "補助法規依據（實際受理依主管機關公告）" if i in REG_IDS else "補助公告",
            "source": "補助王資料庫",
        })
    sup = json.load(open(os.path.join(HERE, "supplement.json"), encoding="utf-8"))["items"]
    for x in sup:
        st = x["status"]
        if st == "開放中" and x.get("deadline") and x["deadline"] < TODAY.isoformat():
            st = "已截止"
        out.append({
            "id": x["id"], "kind": "政府補助", "name": clean(x["name"]), "org": clean(x["org"]),
            "region": x.get("region") or "全國", "tags": x["tags"], "status": st,
            "deadline": x.get("deadline") or "", "deadlineText": roc(x.get("deadline")) or x.get("deadlineText", ""),
            "amount": "", "summary": clean(x["summary"]), "target": clean(x.get("target")),
            "url": x["url"], "updated": x.get("updated") or "", "basis": "補助公告",
            "source": "官方公告核實補入",
        })
    return out, d.get("generated", "")

def tidy_title(t):
    t = t.strip()
    # 來源案名偶有只剩單邊的引號，去掉不成對的「」
    if t.count("「") != t.count("」"):
        t = t.replace("「", "").replace("」", "")
    return t.strip()

def money(n):
    try:
        n = int(n)
    except Exception:
        return ""
    if n <= 0:
        return ""
    if n >= 100000000:
        v = n / 100000000
        return f"{v:,.2f}".rstrip("0").rstrip(".") + " 億元"
    return f"{n:,} 元"

def load_tenders():
    d = json.load(open(TENDER, encoding="utf-8"))
    cases = d["data"]["cases"]
    out = []
    for key, v in cases.items():
        title = v.get("title") or ""
        tags = tags_of(title)
        if not tags or not v.get("url"):
            continue
        dl = v.get("dl") or ""
        awarded = bool(v.get("aw"))
        is_open = bool(dl) and dl >= TODAY.isoformat() and not awarded
        if not is_open and (v.get("pub") or 0) < TENDER_SINCE:
            continue
        if awarded:
            status, stage = "已截止", "已決標"
        elif dl and dl < TODAY.isoformat():
            status, stage = "已截止", ("已流標或廢標" if v.get("fail") else "已截標")
        elif is_open:
            status, stage = "開放中", "招標中"
        else:
            status, stage = "已截止", "公告中（截止日未載）"
        pub = str(v.get("pub") or "")
        pub_iso = f"{pub[:4]}-{pub[4:6]}-{pub[6:]}" if len(pub) == 8 else ""
        budget = money(v.get("budget"))
        parts = []
        if pub_iso:
            parts.append(f"公告日 {roc(pub_iso)}")
        if dl:
            parts.append(f"截止投標 {roc(dl)}")
        if budget:
            parts.append(f"預算金額 {budget}")
        parts.append(stage)
        if awarded and v.get("amt"):
            parts.append(f"決標金額 {money(v.get('amt'))}")
        out.append({
            "id": "t" + re.sub(r"[^0-9A-Za-z]+", "-", key), "kind": "政府標案", "name": tidy_title(clean(title)),
            "org": clean(v.get("unit")), "region": "", "tags": tags, "status": status, "stage": stage,
            "deadline": dl, "deadlineText": roc(dl) if dl else "未載", "published": pub_iso,
            "amount": budget, "summary": "；".join(parts) + "。", "target": "",
            "url": v["url"], "updated": pub_iso, "basis": "政府電子採購網公告", "source": "標案王資料",
            "job": key.split("|", 1)[-1],
        })
    return out, d.get("generated_at", "")

STATUS_ORDER = {"開放中": 0, "即將開放": 1, "常態性/依公告": 2, "已截止": 3}

def esc(s):
    return html.escape(str(s or ""), quote=True)

def build():
    subs, sub_gen = load_subsidies()
    tends, tk_gen = load_tenders()
    items = subs + tends
    # 官方連結若是公報附件檔，改連到同一公告的公報網頁版，避免站上出現檔案連結
    URL_HTML = {
        "https://gazette.nat.gov.tw/EG_FileManager/eguploadpub/eg032176/ch05/type3/gov87/num8/Eg.pdf":
            "https://gazette.nat.gov.tw/egFront/eguploadpubWrapper?metaid=168484&file=/EG_FileManager/eguploadpub/eg032176/ch05/type3/gov87/num8/Eg.htm",
    }
    for x in items:
        if x.get("url") in URL_HTML:
            x["url"] = URL_HTML[x["url"]]
    stats = {
        "total": len(items),
        "subsidy": len(subs),
        "tender": len(tends),
        "openSubsidy": sum(1 for x in subs if x["status"] == "開放中"),
        "openTender": sum(1 for x in tends if x["status"] == "開放中"),
        "AI": sum(1 for x in items if "AI" in x["tags"]),
        "無人機": sum(1 for x in items if "無人機" in x["tags"]),
        "機器人": sum(1 for x in items if "機器人" in x["tags"]),
    }
    updated = NOW.strftime("%Y/%m/%d %H:%M")
    data = {"site": SITE, "updated": NOW.isoformat(timespec="minutes"), "stats": stats, "items": items,
            "upstream": {"subsidy": sub_gen, "tender": tk_gen}}
    json.dump(data, open(os.path.join(HERE, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # 重點推薦：開放中補助優先，其次開放中標案（預算大者優先），每個主題至少一張
    feat = [x for x in subs if x["status"] == "開放中"]
    feat.sort(key=lambda x: x["deadline"] or "9999")
    ot = [x for x in tends if x["status"] == "開放中"]
    def bnum(x):
        try:
            return int(re.sub(r"[^\d]", "", x["amount"]) or 0)
        except Exception:
            return 0
    # 每個主題各挑預算最高的招標中標案，確保 AI、無人機、機器人都出現在推薦區
    for tg in ("無人機", "機器人", "AI"):
        c = sorted([x for x in ot if tg in x["tags"]], key=lambda x: -bnum(x))
        pick = next((x for x in c if x not in feat), None)
        if pick:
            feat.append(pick)
    for x in sorted(ot, key=lambda x: -bnum(x)):
        if len(feat) >= 10:
            break
        if x not in feat:
            feat.append(x)
    feat = feat[:10]

    desc = (f"智機補助王整理 AI 人工智慧、無人機、機器人相關的政府補助與政府標案，"
            f"目前收錄 {stats['total']} 筆（政府補助 {stats['subsidy']} 筆、政府標案 {stats['tender']} 筆），"
            f"可依主題、類型、狀態與關鍵字即時篩選，並附官方公告連結。")
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "@id": BASE + "#org", "name": "仁禾資訊管理", "url": BASE,
             "email": "tommyliu2009@gmail.com"},
            {"@type": "WebSite", "@id": BASE + "#site", "name": SHORT, "alternateName": SITE, "url": BASE,
             "inLanguage": "zh-Hant-TW", "description": desc, "publisher": {"@id": BASE + "#org"},
             "dateModified": NOW.strftime("%Y-%m-%d")},
        ],
    }
    payload = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    feat_ids = json.dumps([x["id"] for x in feat], ensure_ascii=False)

    page = TEMPLATE
    rep = {
        "{{SITE}}": esc(SITE), "{{SHORT}}": esc(SHORT), "{{DESC}}": esc(desc), "{{BASE}}": BASE, "{{GA}}": GA,
        "{{LD}}": json.dumps(ld, ensure_ascii=False), "{{DATA}}": payload, "{{FEAT}}": feat_ids,
        "{{UPDATED}}": updated, "{{TOTAL}}": str(stats["total"]), "{{SUBS}}": str(stats["subsidy"]),
        "{{TEND}}": str(stats["tender"]), "{{OPENSUB}}": str(stats["openSubsidy"]),
        "{{OPENTEND}}": str(stats["openTender"]), "{{AI}}": str(stats["AI"]), "{{DRONE}}": str(stats["無人機"]),
        "{{ROBOT}}": str(stats["機器人"]),
        "{{SUBGEN}}": esc(sub_gen), "{{TKGEN}}": esc(tk_gen[:16].replace("T", " ")),
    }
    for k, v in rep.items():
        page = page.replace(k, v)
    open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(page)
    open(os.path.join(HERE, "CNAME"), "w").write(HOST + "\n")
    open(os.path.join(HERE, ".nojekyll"), "w").write("")
    open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8").write(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n")
    open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url><loc>{BASE}</loc><lastmod>{NOW.strftime("%Y-%m-%d")}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>\n'
        f'  <url><loc>{BASE}companies.html</loc><lastmod>{NOW.strftime("%Y-%m-%d")}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>\n</urlset>\n')
    open(os.path.join(HERE, "favicon.svg"), "w", encoding="utf-8").write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0b3b8c"/>'
        '<circle cx="32" cy="30" r="15" fill="none" stroke="#7dd3fc" stroke-width="4"/><circle cx="26" cy="28" r="3" fill="#fff"/>'
        '<circle cx="38" cy="28" r="3" fill="#fff"/><path d="M25 36h14" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'
        '<path d="M32 15V8" stroke="#7dd3fc" stroke-width="4" stroke-linecap="round"/></svg>\n')
    # llms.txt
    lines = [f"# {SITE}", "", f"> {desc}", "", f"- 網址：{BASE}", f"- 最後更新：{updated}（台北時間）",
             "- 資料來源：補助王資料庫、標案王近 90 天標案資料，以及經官方公告頁核實補入的無人機與機器人補助。",
             "- 日期以民國年表示；實際資格、金額與期限以各主管機關官方公告為準。", "", "## 政府補助", ""]
    for x in sorted(subs, key=lambda x: (STATUS_ORDER.get(x["status"], 9), x["deadline"] or "9999")):
        lines.append(f"- [{x['name']}]({x['url']})｜{'、'.join(x['tags'])}｜{x['status']}｜截止：{x['deadlineText']}｜{x['org']}｜{x['summary']}")
    lines += ["", "## 政府標案（招標中）", ""]
    for x in sorted([x for x in tends if x["status"] == "開放中"], key=lambda x: x["deadline"]):
        lines.append(f"- [{x['name']}]({x['url']})｜{'、'.join(x['tags'])}｜{x['org']}｜{x['summary']}")
    lines += ["", f"## 其他已截止標案", "", f"- 另收錄 {sum(1 for x in tends if x['status'] != '開放中')} 筆近期已截止或已決標的相關標案，詳見首頁列表。", "",
              "## 無人機公司分析", "", f"- [無人機公司分析（2020–2026）]({BASE}companies.html)：整理 2020 至 2026 年公開的無人機政府標案決標與補助核定紀錄，可依公司查看歷年明細。", "",
              "## 維護", "", "維護：仁禾資訊管理", "仁禾資訊管理", "tommyliu2009@gmail.com", "Line 帳號: tommyliu2009", ""]
    open(os.path.join(HERE, "llms.txt"), "w", encoding="utf-8").write("\n".join(lines))
    print(json.dumps(stats, ensure_ascii=False), "updated", updated)

TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{SITE}}</title>
<meta name="description" content="{{DESC}}">
<link rel="canonical" href="{{BASE}}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{{SHORT}}">
<meta property="og:title" content="{{SITE}}">
<meta property="og:description" content="{{DESC}}">
<meta property="og:url" content="{{BASE}}">
<meta property="og:locale" content="zh_Hant_TW">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{{SITE}}">
<meta name="twitter:description" content="{{DESC}}">
<meta name="theme-color" content="#0b3b8c">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{{LD}}</script>
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={{GA}}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', '{{GA}}');
</script>
<style>
:root{--bg:#f4f7fb;--card:#fff;--ink:#14213d;--muted:#5b6780;--brand:#0b3b8c;--brand2:#1d6fe0;--line:#e2e8f2;
--ai:#1d4ed8;--drone:#0f766e;--robot:#b45309;--open:#15803d;--soon:#a16207;--closed:#6b7280;--rule:#6d28d9}
*{box-sizing:border-box}
body{margin:0;font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif;background:var(--bg);color:var(--ink);line-height:1.6}
a{color:var(--brand2)}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}
.tabs a{display:inline-block;padding:8px 14px;border-radius:999px;background:rgba(255,255,255,.14);color:#fff;text-decoration:none;font-weight:700;border:1px solid rgba(255,255,255,.35)}
.tabs a[aria-current="page"]{background:#fff;color:#0b3b8c}
.hero{background:linear-gradient(135deg,#082a66 0%,#0b3b8c 55%,#1d6fe0 100%);color:#fff;padding:28px 16px 34px}
.wrap{max-width:1180px;margin:0 auto}
.hero h1{margin:0 0 6px;font-size:clamp(26px,4vw,40px);letter-spacing:.02em}
.hero h1 small{display:block;font-size:clamp(15px,2vw,20px);font-weight:500;opacity:.92;margin-top:4px}
.hero p{margin:8px 0 0;opacity:.9;max-width:820px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-top:20px}
.stat{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:14px;padding:10px 14px}
.stat b{display:block;font-size:26px;line-height:1.2}
.stat span{font-size:13px;opacity:.9}
.updated{margin-top:12px;font-size:13px;opacity:.85}
main{padding:20px 16px 40px}
section h2{font-size:20px;margin:22px 0 12px}
.filters{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;display:grid;gap:10px;position:sticky;top:0;z-index:5;box-shadow:0 4px 14px rgba(20,33,61,.05)}
.frow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.frow .lbl{font-size:13px;color:var(--muted);min-width:42px}
.chip{border:1px solid var(--line);background:#f8fafc;border-radius:999px;padding:6px 13px;font-size:14px;cursor:pointer;color:var(--ink)}
.chip[aria-pressed="true"]{background:var(--brand);border-color:var(--brand);color:#fff}
input[type=search],select{border:1px solid var(--line);border-radius:10px;padding:8px 12px;font-size:15px;background:#fff;color:var(--ink)}
input[type=search]{flex:1;min-width:200px}
.count{font-size:14px;color:var(--muted);margin:12px 2px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:8px}
.card.feat{border-top:4px solid var(--brand2)}
.badges{display:flex;flex-wrap:wrap;gap:6px}
.b{font-size:12px;border-radius:999px;padding:2px 9px;font-weight:600}
.b.AI{background:#dbeafe;color:var(--ai)} .b.無人機{background:#ccfbf1;color:var(--drone)} .b.機器人{background:#fef3c7;color:var(--robot)}
.b.kind{background:#eef2ff;color:#3730a3} .b.kind.t{background:#f1f5f9;color:#334155}
.b.開放中{background:#dcfce7;color:var(--open)} .b.即將開放{background:#fef9c3;color:var(--soon)} .b.已截止{background:#f3f4f6;color:var(--closed)}
.b.常態{background:#ede9fe;color:var(--rule)}
.card h3{margin:0;font-size:17px;line-height:1.45}
.meta{font-size:14px;color:var(--muted);display:grid;gap:2px}
.meta b{color:var(--ink);font-weight:600}
.sum{font-size:14px;margin:0}
.go{margin-top:auto;align-self:flex-start;display:inline-block;background:var(--brand);color:#fff;text-decoration:none;border-radius:10px;padding:7px 14px;font-size:14px}
.go:hover{background:var(--brand2)}
.empty{padding:30px;text-align:center;color:var(--muted);background:#fff;border-radius:16px;border:1px dashed var(--line)}
.note{font-size:13px;color:var(--muted);margin-top:18px}
footer{background:#0b1f45;color:#dbe4f5;padding:26px 16px;font-size:14px}
footer .ad{margin-top:10px;line-height:1.8}
.more{display:block;margin:18px auto 0;border:1px solid var(--brand);background:#fff;color:var(--brand);border-radius:10px;padding:9px 22px;font-size:15px;cursor:pointer}
@media (max-width:600px){.filters{position:static}.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<header class="hero"><div class="wrap">
  <nav class="tabs" aria-label="專區切換"><a href="./" aria-current="page">補助與標案查詢</a><a href="companies.html">無人機公司分析（2020–2026）</a></nav>

  <h1>智機補助王<small>AI・無人機・機器人政府補助與標案網</small></h1>
  <p>把 AI 人工智慧、無人機、機器人相關的政府補助與政府標案集中在同一頁，依主題、類型與狀態快速找到目前可以申請或投標的機會。</p>
  <div class="stats" aria-label="資料統計">
    <div class="stat"><b>{{TOTAL}}</b><span>收錄總筆數</span></div>
    <div class="stat"><b>{{OPENSUB}}</b><span>開放中補助</span></div>
    <div class="stat"><b>{{OPENTEND}}</b><span>招標中標案</span></div>
    <div class="stat"><b>{{SUBS}}</b><span>政府補助</span></div>
    <div class="stat"><b>{{TEND}}</b><span>政府標案</span></div>
    <div class="stat"><b>{{AI}}</b><span>AI 人工智慧</span></div>
    <div class="stat"><b>{{DRONE}}</b><span>無人機</span></div>
    <div class="stat"><b>{{ROBOT}}</b><span>機器人</span></div>
  </div>
  <div class="updated">最後更新：{{UPDATED}}（台北時間）｜補助資料更新：{{SUBGEN}}｜標案資料更新：{{TKGEN}}</div>
</div></header>
<main class="wrap">
  <section aria-labelledby="feat-h"><h2 id="feat-h">重點推薦：目前開放中</h2><div class="grid" id="feat"></div></section>
  <section aria-labelledby="list-h"><h2 id="list-h">完整資料列表</h2>
  <div class="filters" role="search">
    <div class="frow"><span class="lbl">主題</span>
      <button class="chip" data-f="topic" data-v="全部" aria-pressed="true">全部</button>
      <button class="chip" data-f="topic" data-v="AI" aria-pressed="false">AI 人工智慧</button>
      <button class="chip" data-f="topic" data-v="無人機" aria-pressed="false">無人機</button>
      <button class="chip" data-f="topic" data-v="機器人" aria-pressed="false">機器人</button></div>
    <div class="frow"><span class="lbl">類型</span>
      <button class="chip" data-f="kind" data-v="全部" aria-pressed="true">全部</button>
      <button class="chip" data-f="kind" data-v="政府補助" aria-pressed="false">政府補助</button>
      <button class="chip" data-f="kind" data-v="政府標案" aria-pressed="false">政府標案</button></div>
    <div class="frow"><span class="lbl">狀態</span>
      <button class="chip" data-f="status" data-v="全部" aria-pressed="true">全部</button>
      <button class="chip" data-f="status" data-v="開放中" aria-pressed="false">開放中</button>
      <button class="chip" data-f="status" data-v="即將開放" aria-pressed="false">即將開放</button>
      <button class="chip" data-f="status" data-v="已截止" aria-pressed="false">已截止</button>
      <button class="chip" data-f="status" data-v="常態性/依公告" aria-pressed="false">常態性／依公告</button></div>
    <div class="frow"><span class="lbl">搜尋</span>
      <input type="search" id="q" placeholder="輸入關鍵字，例如：智慧製造、無人機、機械手臂、機關名稱" aria-label="關鍵字搜尋">
      <select id="sort" aria-label="排序方式">
        <option value="open">開放中優先</option>
        <option value="deadline">截止日近到遠</option>
        <option value="updated">最新更新</option>
      </select></div>
  </div>
  <div class="count" id="count" aria-live="polite"></div>
  <div class="grid" id="list"></div>
  <button class="more" id="more" hidden>顯示更多</button>
  <p class="note">資料整理自補助王、標案王的政府公開資料，並補入經官方公告核實的無人機與機器人補助；「常態性／依公告」為補助法規依據，實際受理期間依主管機關公告。日期為民國年。各項資格、金額與期限以官方公告為準，本站非政府機關網站。</p>
  </section>
</main>
<footer><div class="wrap">
  <div>維護：仁禾資訊管理</div>
  <div class="ad">仁禾資訊管理<br><a href="mailto:tommyliu2009@gmail.com">tommyliu2009@gmail.com</a><br>Line 帳號: tommyliu2009</div>
</div></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
(function(){
  var ITEMS = JSON.parse(document.getElementById('data').textContent);
  var FEAT = {{FEAT}};
  var TODAY = new Date(Date.now() + 8*3600*1000).toISOString().slice(0,10);
  // 若頁面產生後日期已過截止日，前端同步把「開放中」改為「已截止」
  ITEMS.forEach(function(x){ if(x.status==='開放中' && x.deadline && x.deadline < TODAY){ x.status='已截止'; if(x.kind==='政府標案') x.stage='已截標'; } });
  var st = {topic:'全部', kind:'全部', status:'全部', q:'', sort:'open'};
  var shown = 60;
  function e(s){ return String(s==null?'':s).replace(/[&<>"']/g, function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];}); }
  function card(x, feat){
    var b = x.tags.map(function(t){return '<span class="b '+e(t)+'">'+e(t==='AI'?'AI 人工智慧':t)+'</span>';}).join('');
    b += '<span class="b kind'+(x.kind==='政府標案'?' t':'')+'">'+e(x.kind)+'</span>';
    var sc = x.status==='常態性/依公告' ? '常態' : x.status;
    b += '<span class="b '+e(sc)+'">'+e(x.status==='開放中' && x.kind==='政府標案' ? '開放中（招標中）' : x.status)+'</span>';
    if(x.kind==='政府標案' && x.stage && x.status!=='開放中') b += '<span class="b 已截止">'+e(x.stage)+'</span>';
    var m = '';
    m += '<div><b>'+(x.kind==='政府標案'?'截止投標':'截止日')+'：</b>'+e(x.deadlineText||'依公告')+'</div>';
    m += '<div><b>'+(x.kind==='政府標案'?'招標機關':'主辦單位')+'：</b>'+e(x.org)+'</div>';
    if(x.region) m += '<div><b>地區：</b>'+e(x.region)+'</div>';
    if(x.amount) m += '<div><b>預算金額：</b>'+e(x.amount)+'</div>';
    if(x.target) m += '<div><b>對象：</b>'+e(x.target)+'</div>';
    if(x.basis && x.basis.indexOf('法規')>=0) m += '<div><b>性質：</b>'+e(x.basis)+'</div>';
    return '<article class="card'+(feat?' feat':'')+'"><div class="badges">'+b+'</div><h3>'+e(x.name)+'</h3><div class="meta">'+m+'</div><p class="sum">'+e(x.summary)+'</p>'+(x.url?'<a class="go" href="'+e(x.url)+'" target="_blank" rel="noopener">前往官方公告</a>':'')+'</article>';
  }
  var byId = {}; ITEMS.forEach(function(x){ byId[x.id]=x; });
  var fl = FEAT.map(function(i){return byId[i];}).filter(function(x){return x && x.status==='開放中';});
  document.getElementById('feat').innerHTML = fl.length ? fl.map(function(x){return card(x,true);}).join('') : '<div class="empty">目前沒有開放中的項目。</div>';
  var ORD = {'開放中':0,'即將開放':1,'常態性/依公告':2,'已截止':3};
  function match(x){
    if(st.topic!=='全部' && x.tags.indexOf(st.topic)<0) return false;
    if(st.kind!=='全部' && x.kind!==st.kind) return false;
    if(st.status!=='全部' && x.status!==st.status) return false;
    if(st.q){ var hay=(x.name+' '+x.org+' '+x.summary+' '+x.target+' '+x.tags.join(' ')+' '+x.kind).toLowerCase(); if(hay.indexOf(st.q)<0) return false; }
    return true;
  }
  function cmp(a,b){
    if(st.sort==='deadline'){
      var ao=a.status==='已截止'?1:0, bo=b.status==='已截止'?1:0;
      if(ao!==bo) return ao-bo;
      if(ao===0) return (a.deadline||'9999').localeCompare(b.deadline||'9999');
      return (b.deadline||'').localeCompare(a.deadline||'');
    }
    if(st.sort==='updated') return (b.updated||'').localeCompare(a.updated||'') || (b.deadline||'').localeCompare(a.deadline||'');
    var d=(ORD[a.status]||9)-(ORD[b.status]||9); if(d) return d;
    if(a.status==='已截止') return (b.deadline||b.updated||'').localeCompare(a.deadline||a.updated||'');
    if(a.kind!==b.kind) return a.kind==='政府補助'?-1:1;
    return (a.deadline||'9999').localeCompare(b.deadline||'9999');
  }
  function render(){
    var r = ITEMS.filter(match).sort(cmp);
    document.getElementById('count').textContent = '符合條件：'+r.length+' 筆（政府補助 '+r.filter(function(x){return x.kind==='政府補助';}).length+'、政府標案 '+r.filter(function(x){return x.kind==='政府標案';}).length+'）';
    document.getElementById('list').innerHTML = r.length ? r.slice(0,shown).map(function(x){return card(x,false);}).join('') : '<div class="empty">沒有符合條件的資料，請調整篩選或關鍵字。</div>';
    var more = document.getElementById('more'); more.hidden = r.length<=shown; more.textContent = '顯示更多（尚有 '+(r.length-shown)+' 筆）';
  }
  document.querySelectorAll('.chip').forEach(function(btn){
    btn.addEventListener('click', function(){
      var f = btn.dataset.f; st[f] = btn.dataset.v; shown = 60;
      document.querySelectorAll('.chip[data-f="'+f+'"]').forEach(function(b){ b.setAttribute('aria-pressed', b===btn ? 'true':'false'); });
      render();
    });
  });
  document.getElementById('q').addEventListener('input', function(ev){ st.q = ev.target.value.trim().toLowerCase(); shown=60; render(); });
  document.getElementById('sort').addEventListener('change', function(ev){ st.sort = ev.target.value; render(); });
  document.getElementById('more').addEventListener('click', function(){ shown += 60; render(); });
  render();
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
