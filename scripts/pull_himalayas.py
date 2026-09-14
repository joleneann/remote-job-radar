"""Pull senior growth, marketing, GTM and product roles open to someone in India
from the Himalayas public jobs API (source: https://himalayas.app/api).

One request per second, page-based search. Writes raw/himalayas-jobs.csv with one
row per job (deduped on application link). Descriptions are dropped to keep the
file small; the job URL holds the full post.
"""
import csv
import json
import os
import time
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "raw", "himalayas-jobs.csv")

QUERIES = ["growth", "marketing", "go-to-market", "gtm", "revops", "revenue operations",
           "lifecycle", "demand generation", "product marketing", "product manager",
           "user research", "consumer insights", "partnerships"]
SENIORITY = "Senior,Manager,Director,Executive"
FIELDS = ["query", "title", "companyName", "companySlug", "employmentType", "seniority",
          "minSalary", "maxSalary", "currency", "salaryPeriod", "locationRestrictions",
          "parentCategories", "pubDate", "expiryDate", "applicationLink", "guid"]


def get(params):
    url = "https://himalayas.app/jobs/api/search?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jolene-job-search/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            raise
    raise RuntimeError("rate limited: " + url)


rows, seen = [], set()
for q in QUERIES:
    page = 1
    while True:
        data = get({"q": q, "country": "IN", "seniority": SENIORITY, "page": page})
        jobs = data.get("jobs", [])
        for j in jobs:
            key = j.get("applicationLink") or j.get("guid")
            if key in seen:
                continue
            seen.add(key)
            row = {f: j.get(f, "") for f in FIELDS if f != "query"}
            row["query"] = q
            for f in ("seniority", "locationRestrictions", "parentCategories"):
                row[f] = "; ".join(row[f] or [])
            rows.append(row)
        total = data.get("totalCount", 0)
        print(f"{q!r} page {page}: {len(jobs)} jobs (total {total})", flush=True)
        if not jobs or page * data.get("limit", 20) >= total:
            break
        page += 1
        time.sleep(1)
    time.sleep(1)

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows)} unique jobs, {len({r['companySlug'] for r in rows})} companies -> {OUT}")
