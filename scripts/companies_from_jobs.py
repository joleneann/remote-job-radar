"""Merge every source, keep titles that match config.py, and write the apply queue
(apply-queue.csv, newest find first) plus one row per company (companies-hiring-now.csv).
"""
import csv
import json
import os
import re
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "raw", "himalayas-jobs.csv")
OUT = os.path.join(BASE, "companies-hiring-now.csv")

import config  # noqa: E402

csv.field_size_limit(10 ** 7)

KEEP = config.TITLE_KEEP_RE
PRODUCT_OK = config.PRODUCT_TITLE_OK_RE
DROP = config.TITLE_DROP_RE
# rough annual USD conversion for the pay signal only
FX = {"USD": 1, "EUR": 1.1, "GBP": 1.27, "CAD": 0.73, "AUD": 0.66, "CHF": 1.12, "SGD": 0.75, "INR": 0.012}


# a place in the title usually means the role is locked there, whatever the board says
PLACE = config.BLOCKED_RE
PLACE_OK = config.OK_PLACE_RE
PAREN_PLACE = re.compile(r"\(([A-Z][a-z]+(?: [A-Z][a-z]+)?)\)")
PAREN_OK = {"Remote", "Global", "Worldwide", "Contract", "Freelance", "Part-Time"} | {p.title() for p in config.OPEN_TO}


def place_locked(title):
    if PLACE_OK.search(title):
        return False
    if PLACE.search(title):
        return True
    return any(m.group(1) not in PAREN_OK for m in PAREN_PLACE.finditer(title))


def suits(title):
    if config.title_dropped(title):
        return False
    if re.search(r"product manager|product lead", title, re.I):
        return bool(PRODUCT_OK.search(title))
    return bool(KEEP.search(title))


def usd(row):
    try:
        v = float(row["maxSalary"])
    except ValueError:
        return 0
    rate = FX.get(row["currency"])
    if not rate:
        return 0
    if row["salaryPeriod"] == "monthly":
        v *= 12
    elif row["salaryPeriod"] == "hourly":
        v *= 2000
    return round(v * rate)


companies = defaultdict(list)
kept = dropped = 0
SOURCES = [SRC, os.path.join(BASE, "raw", "boards-jobs.csv"), os.path.join(BASE, "raw", "ats-jobs.csv")]
seen_jobs = set()


def all_jobs():
    for path in SOURCES:
        if not os.path.exists(path):
            continue
        for r in csv.DictReader(open(path, encoding="utf-8")):
            r["source"] = "himalayas" if path == SRC else r["query"]
            key = (re.sub(r"[^a-z0-9]", "", r["companyName"].lower()), r["title"].strip().lower())
            if key in seen_jobs:
                continue
            seen_jobs.add(key)
            yield r


locked_out = underpaid = 0
for r in all_jobs():
    if place_locked(r["title"]):
        dropped += 1
        continue
    # every source, Himalayas included: recheck location and description, whatever the site's tag says
    if config.lock_reason(r["locationRestrictions"].replace(config.UNKNOWN_WHERE, ""), r.get("description", ""),
                          r["title"]):
        dropped += 1
        locked_out += 1
        continue
    if suits(r["title"]):
        pay = usd(r)
        if pay and pay < config.PAY_FLOOR_USD:
            dropped += 1
            underpaid += 1
            continue
        companies[(re.sub(r"[^a-z0-9]", "", r["companyName"].lower()), r["companyName"])].append(r)
        kept += 1
    else:
        dropped += 1

out = []
for (slug, name), jobs in companies.items():
    top = max(usd(j) for j in jobs)
    types = {j["employmentType"] for j in jobs}
    out.append({
        "company": name,
        "roles": len(jobs),
        "titles": " | ".join(j["title"] for j in jobs),
        "hire_type": "full-time" if any("full" in t.lower() for t in types) else "contract",
        "hires_where": "; ".join(sorted({config.where_label(j["locationRestrictions"]) or "worldwide" for j in jobs})),
        "top_salary_usd": top or "",
        "pay_signal": "150k+ published" if top >= 150000 else ("published under 150k" if top else "pay_unknown"),
        "evidence_url": jobs[0]["guid"],
        "sources": ", ".join(sorted({j["source"] for j in jobs})),
    })

# apply queue: one row per suitable job, best first
# date each job was first found by these scripts; the queue is ordered by it, newest find first
FOUND = os.path.join(BASE, "found-dates.json")
found = json.load(open(FOUND, encoding="utf-8")) if os.path.exists(FOUND) else {}
today = __import__("datetime").date.today().isoformat()
queue = []
for (slug, name), jobs in companies.items():
    for j in jobs:
        found.setdefault(j["guid"], today)
        queue.append({"found": found[j["guid"]], "company": name, "title": j["title"], "type": j["employmentType"],
                      "salary_usd": usd(j) or "", "where": config.where_label(j["locationRestrictions"]) or "worldwide",
                      "posted": j["pubDate"] and __import__("datetime").date.fromtimestamp(int(j["pubDate"])).isoformat(), "apply_url": j["guid"], "source": j["source"], "applied": "", "hiring_manager": "", "notes": ""})
queue.sort(key=lambda q: (q["found"], q["posted"] or ""), reverse=True)  # newest find first, then newest post
json.dump(found, open(FOUND, "w", encoding="utf-8"), indent=0)
with open(os.path.join(BASE, "apply-queue.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(queue[0]))
    w.writeheader()
    w.writerows(queue)
print(f"{len(queue)} jobs -> apply-queue.csv")

out.sort(key=lambda c: (c["hire_type"] != "full-time", -(c["top_salary_usd"] or 0), -c["roles"]))
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
print(f"kept {kept} roles, dropped {dropped} ({locked_out} on location or job text, {underpaid} on published pay); {len(out)} companies -> {OUT}")
print("pay:", {k: sum(c['pay_signal'] == k for c in out) for k in ('150k+ published', 'published under 150k', 'pay_unknown')})
print("full-time:", sum(c['hire_type'] == 'full-time' for c in out))
