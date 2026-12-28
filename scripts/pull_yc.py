"""Y Combinator's public job pages (no login), remote roles."""
import html, json, os, re, urllib.request
from pull_company_boards import RAW, wanted, row
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
rows = {}
for role in ("marketing", "sales-manager", "operations", "product-manager", "support", "all"):
    for tail in ("/remote", ""):
        u = "https://www.ycombinator.com/jobs/role/" + role + tail
        try:
            t = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read().decode()
            m = re.search(r'data-page="([^"]+)"', t)
            jobs = json.loads(html.unescape(m.group(1)))["props"].get("jobPostings") or []
        except Exception as e:
            print(u, "error", str(e)[:80]); continue
        print(u, len(jobs))
        for j in jobs:
            if wanted(j["title"]) and "remote" in str(j.get("location")).lower():
                r = row("yc", "", j.get("companyName"), j["title"], j["location"], "https://www.ycombinator.com" + j["url"], "", "", j.get("salaryRange") or "")
                rows[r["url"]] = r
open(os.path.join(RAW, "boards-yc.jsonl"), "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows.values())
print(len(rows), [(r["title"], r["location"]) for r in rows.values()][:30])
