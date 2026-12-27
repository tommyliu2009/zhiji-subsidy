#!/usr/bin/env python3
"""智機補助王｜無人機公司分析增量更新。

只讀標案王本機每日決標資料（/workspace/tender-king/raw/day 與 archive/day）與本機決標明細快取，
找出尚未收錄的無人機決標案，加入 drone_companies.json，並重算統計。
不呼叫外部 API；新公司的商工背景只在本機既有快取已有資料時補上。
案件索引存在 /workspace/zhiji-research/company-analysis/case_index.json（不公開）。
"""
import glob, gzip, hashlib, json, os, re, unicodedata, datetime as dt
from collections import Counter
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
RES = "/workspace/zhiji-research/company-analysis"
INDEX = os.path.join(RES, "case_index.json")
OUT = os.path.join(ROOT, "drone_companies.json")
DAY_DIRS = [("/workspace/tender-king/raw/archive/day/*.gz", True), ("/workspace/tender-king/raw/day/*.json", False)]
DETAIL_DIRS = ["/workspace/tender-king/raw/detail", os.path.join(RES, "details")]
TODAY = dt.datetime.now(ZoneInfo("Asia/Taipei")).date()

def nfkc(s):
    return unicodedata.normalize("NFKC", str(s or "")).replace("\u3000", " ").strip()

def clean_name(s):
    s = nfkc(s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[\(（][^\)）]*[A-Za-z][^\)）]*[\)）]", "", s)
    s = s.replace("台", "臺")
    s = s.replace("A.I.T.", "A.I.T").replace("A. I. T.", "A.I.T").replace("A. I. T", "A.I.T")
    if s == "工業技術研究院":
        s = "財團法人工業技術研究院"
    if s == "金屬工業研究發展中心":
        s = "財團法人金屬工業研究發展中心"
    return s

def money(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = nfkc(v).replace(",", "").replace("元", "").strip()
    try:
        return int(float(s))
    except Exception:
        return None

DRONE = re.compile(r"無人機|無人飛行|無人航空|無人直升|無人直昇|UAV|UAS|遙控無人|空拍|多旋翼|無人旋翼")
AERIAL_VEHICLE = re.compile(r"航拍|空拍|空污|坡地|定翼|Skydio|飛行|拍攝|測繪|地形|物流無人載具|醫療物流")
SCAN = re.compile(r"無人機|無人載具|無人飛行|無人航空|(?<![A-Za-z])UAV(?![A-Za-z])|(?<![A-Za-z])UAS(?![A-Za-z])|遙控無人|無人直升機|無人旋翼|空拍|多旋翼")

def excluded_reason(title):
    t = nfkc(title)
    if "保險" in t:
        return "保險採購，得標者為保險業者，非無人機供應或服務"
    if re.search(r"水下|ROV|無人船|水面無人|海事無人|測深無人|水面自主船舶", t):
        return "水面或水下無人載具，非航空無人機"
    if "沙盒" in t:
        return "無人載具科技創新沙盒屬跨運具法規實證，非無人機採購"
    if re.search(r"組團參加|行銷推廣|展覽會|展覽暨|交通接駁|參訪活動|國際交流計畫", t):
        return "展覽、參訪或行銷推廣，非無人機採購或服務"
    if re.search(r"法規盤點|管理規則", t):
        return "法規研究，非無人機採購"
    if re.search(r"工程", t) and re.search(r"整修|整建|建置|裝修|訓練場|訓場|練習場|實驗室|教室|鐵塔|停車場|規劃設計", t):
        return "場地或設施工程，非無人機採購或服務"
    if re.search(r"訓場工程|教室整建|實驗室整修|訓練教室", t):
        return "場地或設施工程，非無人機採購或服務"
    if not DRONE.search(t):
        if "無人載具" in t and not AERIAL_VEHICLE.search(t):
            return "僅稱無人載具，無法確認為航空無人機"
        if "無人載具" not in t:
            return "標題未顯示無人機"
    return None

def agency_group(unit):
    u = nfkc(unit)
    if re.search(r"國防|軍備|陸軍|海軍|空軍|憲兵|後備", u):
        return "國防／軍備"
    if re.search(r"農業|農委會|林務|林業|漁業|農田|水土保持局|農村", u):
        return "農業"
    if re.search(r"內政|警察|消防|移民|警政|空中勤務", u):
        return "內政警消"
    if re.search(r"經濟部|產業發展|水利署|標準檢驗|能源", u):
        return "經濟部"
    if re.search(r"交通|公路|高速|民航|氣象|港務|航港|鐵道|觀光", u):
        return "交通"
    if re.search(r"大學|學院|學校|科技大學", u):
        return "學校"
    if re.search(r"市政府|縣政府|市公所|鄉公所|鎮公所|區公所", u):
        return "地方政府"
    return "其他機關"

def winners_from_companies(c):
    c = c or {}
    name_key = c.get("name_key") or {}
    id_key = c.get("id_key") or {}
    idx_to_id = {}
    for iid, keys in id_key.items():
        for k in keys:
            m = re.search(r"投標廠商(\d+)", k)
            if m:
                idx_to_id[m.group(1)] = str(iid)
    wins = []
    for name, keys in name_key.items():
        if any(("得標廠商" in k and "未得標" not in k) for k in keys):
            bid = None
            for k in keys:
                m = re.search(r"投標廠商(\d+)", k)
                if m and m.group(1) in idx_to_id:
                    bid = idx_to_id[m.group(1)]
            wins.append({"name": name, "tax_id": bid or "", "joint": any("共同投標" in k for k in keys), "amount": None})
    return wins

def detail_for(uid, job):
    fn = hashlib.md5(f"{uid}|{job}".encode()).hexdigest() + ".json"
    best = None
    for d in DETAIL_DIRS:
        p = os.path.join(d, fn)
        if not os.path.exists(p):
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        recs = (data.get("api") or {}).get("records") or data.get("recs") or []
        for x in recs:
            typ = str((x.get("brief") or {}).get("type") or x.get("type") or "")
            if "決標" in typ and "無法" not in typ:
                det = x.get("detail") or x
                key = (int(x.get("date") or 0), x.get("filename") or "")
                if best is None or key > best[0]:
                    best = (key, det)
    return best[1] if best else None

def detail_winners(det):
    if not det:
        return []
    items = []
    for k, v in det.items():
        m = re.match(r"決標品項:第(\d+)品項:得標廠商(\d+)(\(共同投標廠商\))?:得標廠商$", k)
        if m and "未得標" not in k:
            amt = money(det.get(f"決標品項:第{m.group(1)}品項:得標廠商{m.group(2)}{m.group(3) or ''}:決標金額"))
            items.append({"name": str(v), "amount": amt, "joint": bool(m.group(3))})
    ids = {}
    for k, v in det.items():
        m = re.match(r"投標廠商:投標廠商(\d+)(?:\(共同投標廠商\)\d*)?:廠商名稱$", k)
        if m:
            iid = det.get(k.replace("廠商名稱", "廠商代碼"))
            if iid:
                ids[clean_name(v)] = str(iid)
    for w in items:
        w["tax_id"] = ids.get(clean_name(w["name"]), "")
    return items

def notice_url(r):
    if r.get("source_url"):
        return r["source_url"]
    if r.get("filename") and r.get("date"):
        return f"https://web.pcc.gov.tw/prkms/tender/common/noticeDate/redirectPublic?ds={r['date']}&fn={r['filename']}.xml"
    return ""

# ---------- 案件索引 ----------
if os.path.exists(INDEX):
    index = json.load(open(INDEX, encoding="utf-8"))
else:
    clean = json.load(open(os.path.join(RES, "tenders_clean.json"), encoding="utf-8"))
    index = {"cases": {}, "excluded": {}}
    for t in clean["tenders"]:
        index["cases"][t["id"]] = {"url": t["url"], "date": t["date"].replace("-", ""), "title": t["title"]}
    json.dump(index, open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

data = json.load(open(OUT, encoding="utf-8"))
known_urls = set()
for c in data["companies"]:
    for x in c["tenders"]:
        known_urls.add(x["url"])
for x in data["unknown_winner_cases"]:
    known_urls.add(x["url"])

# 掃描範圍：索引中最新決標日往前 10 天起，涵蓋補登與更正
latest_known = max([v["date"] for v in index["cases"].values()] or ["20261201"])
start = (dt.datetime.strptime(latest_known, "%Y%m%d") - dt.timedelta(days=10)).strftime("%Y%m%d")

found = {}
scanned = 0
for pattern, gz in DAY_DIRS:
    for f in sorted(glob.glob(pattern)):
        day = os.path.basename(f)[:8]
        if day < start:
            continue
        try:
            d = json.load(gzip.open(f) if gz else open(f, encoding="utf-8"))
        except Exception:
            continue
        scanned += 1
        for r in d.get("records", []):
            b = r.get("brief") or {}
            if b.get("type") not in ("決標公告", "更正決標公告"):
                continue
            title = nfkc(b.get("title"))
            if not SCAN.search(title):
                continue
            key = f"{r.get('unit_id')}|{r.get('job_number')}"
            prev = found.get(key)
            if prev is None or (int(r["date"]), r.get("filename") or "") >= (int(prev["date"]), prev.get("filename") or ""):
                found[key] = r

added, updated, skipped = [], [], []
for key, r in sorted(found.items(), key=lambda kv: int(kv[1]["date"])):
    b = r.get("brief") or {}
    title = nfkc(b.get("title"))
    date = str(r["date"])
    old = index["cases"].get(key)
    url = notice_url(r)
    if old and old["date"] >= date and (old["url"] == url or old["date"] > date):
        continue
    if not old and (url in known_urls):
        continue
    if key in index.get("excluded", {}):
        continue
    reason = excluded_reason(title)
    if reason:
        index.setdefault("excluded", {})[key] = {"date": date, "title": title, "reason": reason}
        skipped.append((title, reason))
        continue
    det = detail_for(r.get("unit_id"), r.get("job_number"))
    amount = money(r.get("award_amount"))
    if amount is None and det:
        amount = money(det.get("決標資料:總決標金額"))
    wins = detail_winners(det) or winners_from_companies(b.get("companies"))
    grouped = {}
    for w in wins:
        k = clean_name(w["name"])
        if k not in grouped:
            grouped[k] = dict(w)
        elif w.get("amount") is not None:
            grouped[k]["amount"] = (grouped[k].get("amount") or 0) + w["amount"]
    wins = list(grouped.values())
    if len(wins) == 1 and wins[0].get("amount") is None:
        wins[0]["amount"] = amount
    case = {
        "key": key, "year": int(date[:4]), "date": f"{date[:4]}-{date[4:6]}-{date[6:8]}", "title": title,
        "agency": nfkc(r.get("unit_name")), "agency_group": agency_group(r.get("unit_name")), "amount": amount,
        "url": url, "winners": wins, "old_url": old["url"] if old else None,
    }
    (updated if old else added).append(case)
    index["cases"][key] = {"url": url, "date": date, "title": title}

print(f"掃描本機每日檔 {scanned} 個（{start} 起），無人機決標候選 {len(found)} 案；新增 {len(added)}、更正 {len(updated)}、排除 {len(skipped)}")
for t, why in skipped:
    print("  排除：", t, "—", why)

if not added and not updated:
    json.dump(index, open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("沒有新的無人機決標案，公司分析資料不變")
    raise SystemExit(0)

companies = {c["id"]: c for c in data["companies"]}
name_index = {}
for c in data["companies"]:
    name_index.setdefault(clean_name(c["name"]), c["id"])
tax_by_name = {clean_name(c["name"]): c["tax_id"] for c in data["companies"] if c.get("tax_id")}

def remove_url(url):
    if not url:
        return
    for c in companies.values():
        c["tenders"] = [x for x in c["tenders"] if x["url"] != url]
    data["unknown_winner_cases"] = [x for x in data["unknown_winner_cases"] if x["url"] != url]

cache = {}
try:
    cache = json.load(open(os.path.join(RES, "g0v_cache.json"), encoding="utf-8"))
except Exception:
    pass

def ensure(name, tax):
    n = clean_name(name)
    tax = str(tax or "") or tax_by_name.get(n, "")
    cid = "id:" + tax if re.fullmatch(r"\d{8}", tax) else None
    if cid and cid in companies:
        return companies[cid]
    if n in name_index:
        return companies[name_index[n]]
    cid = cid or "name:" + n
    if cid in companies:
        return companies[cid]
    prof = cache.get(tax) if tax else None
    kind = "企業" if re.search(r"公司|企業|商行|行號|工作室", n) else ("學研法人" if re.search(r"大學|學院|學校|研究|法人|學會|協會|基金會|公會|醫院", n) else "企業")
    c = {"id": cid, "name": n, "tax_id": tax if re.fullmatch(r"\d{8}", tax) else "", "capital": None, "founded": "",
         "representative": "", "county": "", "status": "", "listing": "", "ticker": "", "unit_kind": kind, "role": "系統整合" if kind == "企業" else kind,
         "intro": "", "qualification": "政府標案得標", "tender_count": 0, "tender_amount": 0, "subsidy_count": 0, "subsidy_amount": 0,
         "latest_year": None, "yearly_tender_amount": {}, "top_agencies": [], "tenders": [], "subsidies": []}
    if isinstance(prof, dict) and prof.get("公司名稱"):
        c["capital"] = money(prof.get("實收資本額(元)") or prof.get("資本總額(元)"))
        c["representative"] = prof.get("代表人姓名") or ""
        m = re.match(r"(.{2,3}?[縣市])", nfkc(prof.get("公司所在地") or ""))
        c["county"] = m.group(1) if m else ""
        c["status"] = prof.get("登記現況") or ""
        fd = prof.get("核准設立日期") or {}
        if isinstance(fd, dict) and fd.get("year"):
            c["founded"] = str(fd["year"])
    companies[cid] = c
    name_index[n] = cid
    return c

for case in updated + added:
    if case["old_url"]:
        remove_url(case["old_url"])
    if not case["winners"]:
        data["unknown_winner_cases"].append({"year": case["year"], "date": case["date"], "title": case["title"], "agency": case["agency"], "amount": case["amount"], "url": case["url"]})
        print("  未列得標廠商：", case["date"], case["title"])
        continue
    for w in case["winners"]:
        c = ensure(w["name"], w.get("tax_id"))
        note = "共同投標成員，決標金額列於代表廠商" if w.get("joint") and w.get("amount") is None else ""
        c["tenders"].append({"year": case["year"], "date": case["date"], "title": case["title"], "agency": case["agency"],
                             "agency_group": case["agency_group"], "amount": w.get("amount"), "case_amount": case["amount"],
                             "joint": bool(w.get("joint")), "amount_note": note, "url": case["url"], "kind": "標案"})
    print(("  更正：" if case in updated else "  新增："), case["date"], case["title"], "｜", "、".join(w["name"] for w in case["winners"]), "｜", case["amount"])

# ---------- 重算 ----------
years_range = list(range(2020, TODAY.year + 1))
out = []
for c in companies.values():
    if not c["tenders"] and not c.get("subsidies"):
        continue
    c["tenders"].sort(key=lambda x: x["date"], reverse=True)
    c["tender_count"] = len(c["tenders"])
    c["tender_amount"] = sum(x["amount"] or 0 for x in c["tenders"] if x.get("amount") is not None)
    ys = [x["year"] for x in c["tenders"] + c.get("subsidies", [])]
    c["latest_year"] = max(ys) if ys else None
    yearly = {str(y): 0 for y in years_range}
    for x in c["tenders"]:
        if x.get("amount"):
            yearly[str(x["year"])] = yearly.get(str(x["year"]), 0) + x["amount"]
    c["yearly_tender_amount"] = yearly
    ag = Counter(x["agency"] for x in c["tenders"])
    c["top_agencies"] = [{"name": n, "count": k} for n, k in ag.most_common(3)]
    has_t, has_s = bool(c["tenders"]), bool(c.get("subsidies"))
    c["qualification"] = "補助＋標案雙棲" if has_t and has_s else ("政府標案得標" if has_t else "獲政府補助")
    if not c.get("intro") or c["intro"].startswith("公開紀錄") or "公開紀錄中的相關案件包括" in c["intro"]:
        bits = []
        if c.get("listing"):
            bits.append(f"{c['listing']}（{c['ticker']}）")
        if c.get("founded"):
            bits.append(f"{c['founded']} 年設立")
        if c.get("county"):
            bits.append(f"登記於{c['county']}")
        if c.get("status"):
            bits.append(f"登記現況：{c['status']}")
        observed = []
        for x in sorted(c["tenders"] + c.get("subsidies", []), key=lambda z: z["year"], reverse=True):
            if x["title"] not in observed:
                observed.append(x["title"])
            if len(observed) >= 2:
                break
        intro = "；".join(bits)
        if observed:
            intro = (intro + "。" if intro else "") + "公開紀錄中的相關案件包括：" + "、".join(observed) + "。"
        c["intro"] = intro or "公開商工登記未取得可核對的公司背景，以下僅列收錄的補助與標案紀錄。"
    out.append(c)
out.sort(key=lambda c: (c["tender_amount"], c["tender_count"], c["subsidy_amount"]), reverse=True)
data["companies"] = out

case_amount = {}
for c in out:
    for x in c["tenders"]:
        case_amount.setdefault(x["url"], (x["year"], x.get("case_amount")))
for x in data["unknown_winner_cases"]:
    case_amount.setdefault(x["url"], (x["year"], x.get("amount")))
years = []
for y in years_range:
    tc = sum(1 for yy, _ in case_amount.values() if yy == y)
    ta = sum((a or 0) for yy, a in case_amount.values() if yy == y)
    subs = {}
    for c in out:
        for s in c.get("subsidies", []):
            subs.setdefault((s["url"], s["title"], s.get("record_amount")), (s["year"], s.get("record_amount")))
    years.append({"year": y, "tender_count": tc, "tender_amount": ta,
                  "subsidy_count": sum(1 for yy, _ in subs.values() if yy == y),
                  "subsidy_amount": sum((a or 0) for yy, a in subs.values() if yy == y)})
data["years"] = years
kpi = data["kpi"]
kpi["entities"] = len(out)
kpi["companies"] = sum(1 for c in out if c["unit_kind"] == "企業")
kpi["research"] = sum(1 for c in out if c["unit_kind"] == "學研法人")
kpi["other"] = sum(1 for c in out if c["unit_kind"] == "其他")
kpi["tender_count"] = len(case_amount)
kpi["tender_amount"] = sum((a or 0) for _, a in case_amount.values())
kpi["tender_unknown_winner"] = len(data["unknown_winner_cases"])
kpi["with_tax_id"] = sum(1 for c in out if c.get("tax_id"))
kpi["with_profile"] = sum(1 for c in out if c.get("capital") is not None or c.get("founded"))
ag_amt, ag_cnt = Counter(), Counter()
seen = set()
for c in out:
    for x in c["tenders"]:
        if x["url"] in seen:
            continue
        seen.add(x["url"])
        ag_amt[x["agency_group"]] += x.get("case_amount") or 0
        ag_cnt[x["agency_group"]] += 1
for x in data["unknown_winner_cases"]:
    if x["url"] not in seen:
        seen.add(x["url"])
data["agency_rank"] = [{"name": n, "amount": a, "count": ag_cnt[n]} for n, a in ag_amt.most_common(8)]
roles = Counter(c["role"] for c in out)
data["role_dist"] = [{"name": n, "count": k} for n, k in roles.most_common()]
data["generated"] = TODAY.isoformat()
data["range"] = f"2020–{TODAY.year}"
json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(index, open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("已更新 drone_companies.json：", json.dumps(kpi, ensure_ascii=False))
