"""Recheck every job ever put in front of you (seen-jobs.txt, found-dates.json, apply-queue.csv)
against the current filters in config.py, refetching each job's live data.

Writes all-jobs-checked.csv (every job, keep or drop, with the reason) and all-jobs-kept.csv.
Uses no Serper credits.
"""
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
from datetime import date, datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import config  # noqa: E402
import search_ats as ats  # noqa: E402

csv.field_size_limit(10 ** 7)
ns = {"__file__": os.path.join(BASE, "scripts", "companies_from_jobs.py")}
exec(open(ns["__file__"], encoding="utf-8").read().split("companies = defaultdict")[0], ns)
place_locked, suits, usd = ns["place_locked"], ns["suits"], ns["usd"]

# ---------------------------------------------------------------- every job you've been given
urls = set(open(os.path.join(BASE, "seen-jobs.txt"), encoding="utf-8").read().split())
found = json.load(open(os.path.join(BASE, "found-dates.json"), encoding="utf-8"))
urls |= set(found)
queue = {r["apply_url"]: r for r in csv.DictReader(open(os.path.join(BASE, "apply-queue.csv"), encoding="utf-8"))}
urls |= set(queue)

# rows already pulled today carry descriptions; reuse them
known = {}
for f in ("himalayas-jobs.csv", "boards-jobs.csv", "ats-jobs.csv"):
    p = os.path.join(BASE, "raw", f)
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            known[r["guid"]] = r


def iso(ts):
    try:
        return date.fromtimestamp(int(float(ts))).isoformat()
    except (TypeError, ValueError, OSError):
        return ""


himalayas_cache = {}


def himalayas_job(url):
    """Himalayas has no single-job API: page through that company's listings and match the URL."""
    slug = urllib.parse.urlparse(url).path.split("/")[2]
    if slug not in himalayas_cache:
        jobs = []
        for page in range(1, 6):
            try:
                data = json.loads(ats.http("https://himalayas.app/jobs/api/search?" +
                                           urllib.parse.urlencode({"company": slug, "page": page})))
            except (urllib.error.URLError, ValueError, TimeoutError):
                break
            jobs += data.get("jobs", [])
            time.sleep(1)
            if len(jobs) >= data.get("totalCount", 0) or not data.get("jobs"):
                break
        himalayas_cache[slug] = {j.get("guid"): j for j in jobs}
    j = himalayas_cache[slug].get(url)
    if not j:
        return None
    return {"title": j.get("title", ""), "company": j.get("companyName", ""),
            "location": "; ".join(j.get("locationRestrictions") or []),
            "text": config.plain_text(j.get("description", "")), "posted": iso(j.get("pubDate")),
            "type": j.get("employmentType", ""),
            "row": {"maxSalary": str(j.get("maxSalary") or ""), "currency": j.get("currency") or "",
                    "salaryPeriod": j.get("salaryPeriod") or ""}}


def live(url):
    if url in known:
        r = known[url]
        return {"title": r["title"], "company": r["companyName"], "location": r["locationRestrictions"],
                "text": r.get("description", ""), "posted": iso(r["pubDate"]), "type": r["employmentType"], "row": r}
    if "himalayas.app" in url:
        return himalayas_job(url)
    d = ats.job_details(url)
    time.sleep(0.5)
    if not d or not (d["title"] or d["text"]):
        return None
    if d["remote"] is False:
        d["text"] = "hybrid " + d["text"]  # the site's own remote setting says not remote
    return {"title": d["title"], "company": d["company"], "location": d["location"], "text": d["text"],
            "posted": iso(d["posted"]) if d["posted"] else "", "type": "",
            "row": {"maxSalary": str(d["salary_max"] or ""), "currency": "USD", "salaryPeriod": "annual"}}


out = []
for i, url in enumerate(sorted(urls), 1):
    q = queue.get(url, {})
    j = live(url)
    if not j:
        out.append({"keep": "no", "reason": "no longer listed or page unreachable", "company": q.get("company", ""),
                    "title": q.get("title", ""), "type": "", "salary_usd": "", "where": "", "posted": "",
                    "found": found.get(url, ""), "link": url})
        continue
    title, loc = j["title"] or q.get("title", ""), (j["location"] or "").replace(config.UNKNOWN_WHERE, "")
    pay = usd(j["row"]) if j["row"].get("maxSalary") else 0
    if place_locked(title):
        reason = "title names another region"
    elif not suits(title):
        reason = "title outside your roles (sales, junior, other functions)"
    else:
        reason = config.lock_reason(loc, j["text"], title) or (
            f"published pay under ${config.PAY_FLOOR_USD:,}" if pay and pay < config.PAY_FLOOR_USD else "")
    t = (j["type"] or "").lower()
    out.append({"keep": "no" if reason else "yes", "reason": reason, "company": j["company"] or q.get("company", ""),
                "title": title, "type": "Contract" if "contract" in t else ("Full-time" if t else ""),
                "salary_usd": pay or "", "where": config.where_label(loc) or "worldwide", "posted": j["posted"],
                "found": found.get(url, ""), "link": url})
    if i % 50 == 0:
        print(f"{i}/{len(urls)} checked", flush=True)

out.sort(key=lambda r: (r["keep"] != "yes", r["posted"] == "", r["posted"]), reverse=False)
kept = sorted([r for r in out if r["keep"] == "yes"], key=lambda r: r["posted"] or "", reverse=True)
fields = list(out[0])
for name, rows in (("all-jobs-checked.csv", out), ("all-jobs-kept.csv", kept)):
    with open(os.path.join(BASE, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
from collections import Counter
print(f"{len(out)} jobs rechecked, {len(kept)} kept")
print(Counter(r["reason"].split(":")[0] for r in out if r["keep"] == "no").most_common())
