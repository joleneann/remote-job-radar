"""Pull remote jobs from free job site feeds and keep those open where you live (config.py),
at any age. Writes raw/boards-jobs.csv in the same columns as
raw/himalayas-jobs.csv so companies_from_jobs.py can read both.

Sources (credit each site and link to its job page); sections are set in config.py:
  Real Work From Anywhere and We Work Remotely (RSS sections), Jobicy (industry and region),
  Remote OK (tags), 4dayweek.io (categories, your country), Working Nomads and Remotive (no filter).
  Titles are matched afterwards in companies_from_jobs.py.
"""
import csv
import email.utils
import html
import json
import os
import re
import time
import urllib.parse
import http.client
import urllib.error
import urllib.request

import config

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
OUT = os.path.join(RAW, "boards-jobs.csv")
os.makedirs(RAW, exist_ok=True)
NOW = time.time()
UA = {"User-Agent": "Mozilla/5.0 (remote-job-radar)"}

FIELDS = ["query", "title", "companyName", "companySlug", "employmentType", "seniority",
          "minSalary", "maxSalary", "currency", "salaryPeriod", "locationRestrictions",
          "parentCategories", "pubDate", "expiryDate", "applicationLink", "guid", "description"]

OPEN_TO = config.OPEN_RE  # places that include you, set in config.py


def fetch(url, name):
    path = os.path.join(RAW, name)
    req = urllib.request.Request(url, headers=UA)
    for tries_left in (2, 1, 0):          # a slow site gets two more chances
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            break
        except (TimeoutError, ConnectionError, http.client.IncompleteRead, urllib.error.URLError):
            if not tries_left:
                raise
            time.sleep(5)
    open(path, "wb").write(data)
    time.sleep(1)
    return data.decode("utf-8", "replace")


def where(text):
    """'' = worldwide, 'not stated, check' = blank or bare 'Remote', a region that includes you,
    or None = locked to somewhere else."""
    label = config.where_label(text)
    if label in ("", config.UNKNOWN_WHERE) or OPEN_TO.search(label):
        return label
    return None if config.BLOCKED_RE.search(label) else config.UNKNOWN_WHERE


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


rows = []


def add(source, title, company, loc, ts, url, jtype="", smin="", smax="", cur="USD", text=""):
    # keep everything: judge.py reads the full ad and decides. Filtering here on single words
    # ("hybrid", "onsite") used to throw away good jobs.
    if not title or not company:
        return
    w, body = (loc or "").strip(), config.plain_text(text)
    ts = ts or NOW
    rows.append({"query": source, "title": html.unescape(title).strip(), "companyName": html.unescape(company).strip(),
                 "companySlug": slug(company), "employmentType": jtype or "Full Time", "seniority": "",
                 "minSalary": smin or "", "maxSalary": smax or "", "currency": cur if smax else "",
                 "salaryPeriod": "annual" if smax else "", "locationRestrictions": w, "parentCategories": "",
                 "pubDate": int(ts), "expiryDate": "", "applicationLink": url, "guid": url, "description": body})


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
for cat in config.RWFA_CATEGORIES:
    for get in rss_items(fetch(f"https://www.realworkfromanywhere.com/{cat}/rss.xml", f"rwfa-{cat}.xml")):
        title = re.sub(r"\s+at\s+[^@]+$", "", get("title"))
        add("realworkfromanywhere", title, get("author"), "Worldwide (site rule)", rss_ts(get("pubDate")), get("link"),
            text=get("description"))

# We Work Remotely: region field, title is "Company: Role"
for cat in config.WWR_CATEGORIES:
    for get in rss_items(fetch(f"https://weworkremotely.com/categories/{cat}.rss", f"wwr-{cat}.xml")):
        company, _, title = get("title").partition(":")
        add("weworkremotely", title, company, get("region"), rss_ts(get("pubDate")), get("link"), get("type"),
            text=get("description"))

# Jobicy: category and region filters (its tag search matches job text and returns thousands)
for geo in config.JOBICY_GEOS:
    for ind in config.JOBICY_INDUSTRIES:
        d = json.loads(fetch(f"https://jobicy.com/api/v2/remote-jobs?count=200&geo={geo}&industry={ind}",
                             f"jobicy-{geo}-{ind}.json"))
        for j in d.get("jobs", []):
            ts = time.mktime(time.strptime(j["pubDate"][:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")) if j.get("pubDate") else 0
            add("jobicy", j["jobTitle"], j["companyName"], j.get("jobGeo", ""), ts, j["url"],
                ", ".join(j.get("jobType") or []), j.get("annualSalaryMin"), j.get("annualSalaryMax"),
                j.get("salaryCurrency") or "USD", text=j.get("jobDescription", ""))

# Remote OK: tag searches (only "marketing" and "growth" exist among target tags)
for tag in config.REMOTEOK_TAGS:
    for j in json.loads(fetch(f"https://remoteok.com/api?tag={tag}", f"remoteok-{tag}.json"))[1:]:
        add("remoteok", j.get("position"), j.get("company"), j.get("location", ""), j.get("epoch"), j.get("url"),
            "", j.get("salary_min") or "", j.get("salary_max") or "", text=j.get("description", ""))

# Working Nomads
for j in json.loads(fetch("https://www.workingnomads.com/api/exposed_jobs/", "workingnomads.json")):
    ts = time.mktime(time.strptime(j["pub_date"][:19], "%Y-%m-%dT%H:%M:%S")) if j.get("pub_date") else 0
    add("workingnomads", j["title"], j["company_name"], j.get("location", ""), ts, j["url"],
        text=j.get("description", ""))

# 4dayweek.io v2: remote roles in your categories that allow your country
d = json.loads(fetch(f"https://4dayweek.io/api/v2/jobs?work_arrangement=remote&country={urllib.parse.quote(config.HOME_COUNTRY)}"
                     f"&category={config.FOURDAYWEEK_CATEGORIES}&limit=100", "4dayweek.json"))
for j in d.get("data", d.get("jobs", [])):
    ts = j.get("posted_at")
    if isinstance(ts, str):
        ts = time.mktime(time.strptime(ts[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S"))
    company = (j.get("company") or {}).get("name", "") if isinstance(j.get("company"), dict) else j.get("company", "")
    add("4dayweek", j.get("title"), company, config.HOME_COUNTRY, ts, j.get("url"),
        "Full Time" if (j.get("contract_type") or "permanent") == "permanent" else "Contractor",
        text=j.get("description", ""))

# Remotive (small public feed)
for j in json.loads(fetch("https://remotive.com/api/remote-jobs", "remotive.json")).get("jobs", []):
    ts = time.mktime(time.strptime(j["publication_date"][:19], "%Y-%m-%dT%H:%M:%S"))
    add("remotive", j["title"], j["company_name"], j.get("candidate_required_location", ""), ts, j["url"],
        (j.get("job_type") or "").replace("_", " ").title(), text=j.get("description", ""))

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
print(f"{len(unique)} jobs open to you -> {OUT}")
print(Counter(r["query"] for r in unique))
