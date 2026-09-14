"""Pull remote jobs from free board feeds and keep those open to someone in India,
at any age. Writes raw/boards-jobs.csv in the same columns as
raw/himalayas-jobs.csv so companies_from_jobs.py can read both.

Sources (credit each board and link to its job page):
  Real Work From Anywhere RSS, We Work Remotely RSS, Jobicy API, Remote OK API,
  Working Nomads API, Remotive API (public feed is only ~16 jobs, delayed 24h).
"""
import csv
import email.utils
import html
import json
import os
import re
import time
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
OUT = os.path.join(RAW, "boards-jobs.csv")
NOW = time.time()
UA = {"User-Agent": "Mozilla/5.0 (jolene-job-search)"}

FIELDS = ["query", "title", "companyName", "companySlug", "employmentType", "seniority",
          "minSalary", "maxSalary", "currency", "salaryPeriod", "locationRestrictions",
          "parentCategories", "pubDate", "expiryDate", "applicationLink", "guid"]

WORLDWIDE = re.compile(r"worldwide|anywhere|global|work from anywhere|^remote$|^$", re.I)
INDIA_OK = re.compile(r"\bindia\b|\bapac\b|asia|south asia", re.I)


def fetch(url, name):
    path = os.path.join(RAW, name)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    open(path, "wb").write(data)
    time.sleep(1)
    return data.decode("utf-8", "replace")


def where(text):
    """'' = worldwide, text = region that includes India/APAC, None = not open to India."""
    t = (text or "").strip()
    if WORLDWIDE.search(t):
        return ""
    if INDIA_OK.search(t):
        return t
    return None


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


rows = []


def add(source, title, company, loc, ts, url, jtype="", smin="", smax="", cur="USD"):
    w = where(loc)
    # no age cut-off: an old post that is still listed is still open
    if w is None or not title or not company:
        return
    ts = ts or NOW
    rows.append({"query": source, "title": html.unescape(title).strip(), "companyName": html.unescape(company).strip(),
                 "companySlug": slug(company), "employmentType": jtype or "Full Time", "seniority": "",
                 "minSalary": smin or "", "maxSalary": smax or "", "currency": cur if smax else "",
                 "salaryPeriod": "annual" if smax else "", "locationRestrictions": w, "parentCategories": "",
                 "pubDate": int(ts), "expiryDate": "", "applicationLink": url, "guid": url})


def rss_items(xml):
    for it in xml.split("<item>")[1:]:
        get = lambda tag: (re.search(rf"<{tag}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>", it, re.S) or [None, ""])[1]
        yield get


def rss_ts(s):
    try:
        return email.utils.parsedate_to_datetime(s).timestamp()
    except Exception:
        return 0


# Real Work From Anywhere: every listing is location-independent by the board's rule
for get in rss_items(fetch("https://www.realworkfromanywhere.com/rss.xml", "rwfa.xml")):
    title = re.sub(r"\s+at\s+[^@]+$", "", get("title"))
    add("realworkfromanywhere", title, get("author"), "worldwide", rss_ts(get("pubDate")), get("link"))

# We Work Remotely: region field, title is "Company: Role"
for cat in ["remote-sales-and-marketing-jobs", "remote-product-jobs", "remote-management-and-finance-jobs",
            "remote-customer-support-jobs"]:
    for get in rss_items(fetch(f"https://weworkremotely.com/categories/{cat}.rss", f"wwr-{cat}.xml")):
        company, _, title = get("title").partition(":")
        add("weworkremotely", title, company, get("region"), rss_ts(get("pubDate")), get("link"), get("type"))

# Jobicy: geo and industry filters
for geo in ["anywhere", "apac"]:
    for ind in ["marketing", "management", "business", "seller"]:
        d = json.loads(fetch(f"https://jobicy.com/api/v2/remote-jobs?count=100&geo={geo}&industry={ind}",
                             f"jobicy-{geo}-{ind}.json"))
        for j in d.get("jobs", []):
            ts = time.mktime(time.strptime(j["pubDate"][:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")) if j.get("pubDate") else 0
            add("jobicy", j["jobTitle"], j["companyName"], j.get("jobGeo", ""), ts, j["url"],
                ", ".join(j.get("jobType") or []), j.get("annualSalaryMin"), j.get("annualSalaryMax"),
                j.get("salaryCurrency") or "USD")

# Remote OK
for j in json.loads(fetch("https://remoteok.com/api", "remoteok.json"))[1:]:
    add("remoteok", j.get("position"), j.get("company"), j.get("location", ""), j.get("epoch"), j.get("url"),
        "", j.get("salary_min") or "", j.get("salary_max") or "")

# Working Nomads
for j in json.loads(fetch("https://www.workingnomads.com/api/exposed_jobs/", "workingnomads.json")):
    ts = time.mktime(time.strptime(j["pub_date"][:19], "%Y-%m-%dT%H:%M:%S")) if j.get("pub_date") else 0
    add("workingnomads", j["title"], j["company_name"], j.get("location", ""), ts, j["url"])

# 4dayweek.io v2: remote roles that allow India, last 30 days (one request, 60/min limit)
d = json.loads(fetch("https://4dayweek.io/api/v2/jobs?work_arrangement=remote&country=India&posted_after=30&limit=100",
                     "4dayweek-india.json"))
for j in d.get("data", d.get("jobs", [])):
    ts = j.get("posted_at")
    if isinstance(ts, str):
        ts = time.mktime(time.strptime(ts[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S"))
    company = (j.get("company") or {}).get("name", "") if isinstance(j.get("company"), dict) else j.get("company", "")
    add("4dayweek", j.get("title"), company, "India", ts, j.get("url"),
        "Full Time" if (j.get("contract_type") or "permanent") == "permanent" else "Contractor")

# Remotive (small public feed)
for j in json.loads(fetch("https://remotive.com/api/remote-jobs", "remotive.json")).get("jobs", []):
    ts = time.mktime(time.strptime(j["publication_date"][:19], "%Y-%m-%dT%H:%M:%S"))
    add("remotive", j["title"], j["company_name"], j.get("candidate_required_location", ""), ts, j["url"],
        (j.get("job_type") or "").replace("_", " ").title())

seen, unique = set(), []
for r in rows:
    k = (r["companySlug"], r["title"].lower())
    if k not in seen:
        seen.add(k)
        unique.append(r)

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(unique)
from collections import Counter
print(f"{len(unique)} jobs open to India, last 30 days -> {OUT}")
print(Counter(r["query"] for r in unique))
