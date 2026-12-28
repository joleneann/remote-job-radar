"""Read venture funds' portfolio job boards that run on Getro (public search), remote roles only.
Boards are listed in data/fund-boards.txt. Writes raw/boards-funds.jsonl (no job text: the full ad is read later)
and adds any new Greenhouse, Lever or Ashby company to data/extra-boards.txt."""
import json, os, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pull_company_boards import BASE, RAW, wanted, row

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Content-Type": "application/json", "Accept": "application/json"}
QUERIES = ["growth", "marketing", "go to market", "GTM", "revenue operations", "lifecycle", "demand generation",
           "head of", "customer success", "partnerships", "community", "retention"]


def call(url, body=None):
    return urllib.request.urlopen(urllib.request.Request(url, data=body and json.dumps(body).encode(), headers=UA), timeout=25).read().decode("utf-8", "replace")


def fund(url):
    out = {}
    try:
        m = re.search(r'"network":\{"id":"?(\d+)', call(url))
        if not m:
            return url, None, {}
        for q in QUERIES:
            for page in range(5):
                jobs = json.loads(call(f"https://api.getro.com/api/v2/collections/{m.group(1)}/search/jobs",
                                       {"hitsPerPage": 100, "page": page, "query": q, "filters": {"work_mode": ["remote"]}}))["results"]["jobs"]
                for j in jobs:
                    if j.get("work_mode") == "remote" and wanted(j["title"]):
                        r = row("funds", j["organization"].get("slug"), j["organization"].get("name"), j["title"],
                                " / ".join(x["name"] for x in j.get("location_details") or []) or "; ".join(j.get("searchable_locations") or []),
                                j["url"].split("?")[0], "", "")
                        import time
                        r["posted"] = time.strftime("%Y-%m-%d", time.gmtime(j.get("created_at") or 0))
                        if j.get("compensation_public") and j.get("compensation_amount_max_cents"):
                            r["pay"] = f"{j.get('compensation_currency')} {(j.get('compensation_amount_min_cents') or 0)//100}-{j['compensation_amount_max_cents']//100} {j.get('compensation_period')}"
                        out[r["url"]] = r
                if len(jobs) < 20:
                    break
        return url, m.group(1), out
    except Exception as e:
        return url, "error " + str(e)[:80], out


if __name__ == "__main__":
    urls = [u.strip() for u in open(os.path.join(BASE, "data", "fund-boards.txt")) if u.strip()]
    rows = {}
    with ThreadPoolExecutor(6) as ex:
        for u, i, o in ex.map(fund, urls):
            print(u, i, len(o)); rows.update(o)
    open(os.path.join(RAW, "boards-funds.jsonl"), "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows.values())
    extra = os.path.join(BASE, "data", "extra-boards.txt")
    known = set(open(extra, encoding="utf-8").read().split()) if os.path.exists(extra) else set()
    links = " ".join(rows)
    new = {f"https://{h}/{c}" for pat, h in ((r"greenhouse\.io/([A-Za-z0-9_-]+)/", "boards.greenhouse.io"), (r"lever\.co/([A-Za-z0-9._-]+)/", "jobs.lever.co"),
                                            (r"ashbyhq\.com/([A-Za-z0-9._%-]+)/", "jobs.ashbyhq.com")) for c in re.findall(pat, links)} - known
    open(extra, "w", encoding="utf-8").write("\n".join(sorted(known | new)) + "\n")
    print(len(rows), "remote roles,", len(new), "new companies to scan")
