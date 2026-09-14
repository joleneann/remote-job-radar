"""List 1, hiring now: turn raw/himalayas-jobs.csv into one row per company,
keeping only roles that suit Jolene (growth, marketing, GTM, RevOps, lifecycle,
research, growth-flavoured product). Writes companies-hiring-now.csv.
"""
import csv
import json
import os
import re
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "raw", "himalayas-jobs.csv")
OUT = os.path.join(BASE, "companies-hiring-now.csv")

KEEP = re.compile(r"growth|marketing|marketer|lifecycle|go.to.market|\bgtm\b|revops|revenue op|"
                  r"demand gen|acquisition|activation|retention|\bcrm\b|user research|ux research|"
                  r"consumer insight|market research|brand|community|monetization|monetisation|"
                  r"chief of staff|general manager|founder.?s office|media buy|ads manager|"
                  r"paid (social|search|media)|performance|affiliate|\bugc\b|\bseo\b|revenue strategy|onboarding manager", re.I)
PRODUCT_OK = re.compile(r"growth|activation|retention|monetization|monetisation|lifecycle|"
                        r"onboarding|conversion|funnel|experiment", re.I)
DROP = re.compile(r"account executive|sales (manager|director|representative|lead)|\bsdr\b|\bbdr\b|"
                  r"engineer(?!ing manager)|developer|designer|intern\b|junior|entry|"
                  r"data scientist|analyst|accountant|recruiter|talent acquisition|legal|counsel|"
                  r"representative|student|assistant|talent community|accelerator program|trainee|"
                  r"business development|account manager|specialist|coordinator|\bva\b|virtual assistant", re.I)
# rough annual USD conversion for the pay signal only
FX = {"USD": 1, "EUR": 1.1, "GBP": 1.27, "CAD": 0.73, "AUD": 0.66, "CHF": 1.12, "SGD": 0.75, "INR": 0.012}


# a place in the title usually means the role is locked there, whatever the board says
PLACE = re.compile(r"\b(emea|dach|uk&?i|uk|anz|latam|nordics?|benelux|cis|federal|japan|korea|china|"
                   r"hong kong|middle east|mena|europe|eu|us|usa|u\.s\.|north america|americas|canada|"
                   r"germany|france|spain|italy|brazil|mexico|australia|new zealand|singapore|israel|"
                   r"poland|netherlands|turkey|africa|gcc|uae|saudi)\b", re.I)
PLACE_OK = re.compile(r"india|apac|asia|global|worldwide|anywhere|international", re.I)
PAREN_PLACE = re.compile(r"\(([A-Z][a-z]+(?: [A-Z][a-z]+)?)\)")
PAREN_OK = {"Remote", "Global", "Worldwide", "India", "Apac", "Asia", "Contract", "Freelance", "Part-Time"}


def place_locked(title):
    if PLACE_OK.search(title):
        return False
    if PLACE.search(title):
        return True
    return any(m.group(1) not in PAREN_OK for m in PAREN_PLACE.finditer(title))


def suits(title):
    if DROP.search(title) and not re.search(r"(growth|gtm|marketing) engineer", title, re.I):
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


for r in all_jobs():
    if place_locked(r["title"]):
        dropped += 1
        continue
    # sales and product management are out (her call, 2026-09-15); growth-flavoured product titles stay
    if suits(r["title"]):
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
        "hires_where": "worldwide" if any(not j["locationRestrictions"] for j in jobs) else "india named",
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
                      "salary_usd": usd(j) or "", "where": j["locationRestrictions"] or "worldwide",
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
print(f"kept {kept} roles, dropped {dropped}; {len(out)} companies -> {OUT}")
print("pay:", {k: sum(c['pay_signal'] == k for c in out) for k in ('150k+ published', 'published under 150k', 'pay_unknown')})
print("full-time:", sum(c['hire_type'] == 'full-time' for c in out))
