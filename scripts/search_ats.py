"""Find jobs posted in the past week on company careers pages (ATS boards) through
Google search (Serper.dev), then check each job's own data for remote status and
location, dropping anything hybrid, on-site or locked to a country outside India/APAC.

Writes:
  raw/serper-<date>.json   raw search results
  raw/ats-checked.csv      every result with keep/drop and the reason
  raw/ats-jobs.csv         kept jobs, same columns as raw/himalayas-jobs.csv

Needs SERPER_API_KEY in hiring-managers/.env
"""
import csv
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) jolene-job-search"}

# boards bundled into one search each to save credits; the small ones share a single search
SITE_BUNDLES = [["boards.greenhouse.io", "job-boards.greenhouse.io"], ["jobs.lever.co"], ["jobs.ashbyhq.com"],
                ["apply.workable.com"],
                ["ats.rippling.com", "breezy.hr", "recruitee.com", "careers.smartrecruiters.com", "teamtailor.com",
                 "jobs.personio.com", "app.dover.com"]]

GROUPS = {
    "gtm": ["GTM engineer", "go-to-market engineer", "growth engineer", "revops", "revenue operations",
            "GTM operations", "marketing operations"],
    "growth": ["head of growth", "growth lead", "growth manager", "growth marketing", "growth product",
               "lifecycle", "retention", "demand generation", "performance marketing"],
    "marketing": ["head of marketing", "VP marketing", "director of marketing", "product marketing",
                  "marketing lead"],
}
MAX_PAGES = 3  # 5 bundles x 3 groups = 15 searches; extra pages only while results are new
# junior and hybrid titles are removed in Python, not in the query: Google reads only 32 words

FIELDS = ["query", "title", "companyName", "companySlug", "employmentType", "seniority",
          "minSalary", "maxSalary", "currency", "salaryPeriod", "locationRestrictions",
          "parentCategories", "pubDate", "expiryDate", "applicationLink", "guid"]

# ---------------------------------------------------------------- remote rules
OK_PLACE = re.compile(r"\b(india|apac|asia|asia[- ]pacific|worldwide|anywhere|global|international)\b", re.I)
# letter boundaries instead of \b so "U.S.", "(US)" and "US US" all match
LOCKED_PLACE = re.compile(
    r"(?<![a-z])(united states|usa|u\.s\.?|us|us only|us-based|canada|united kingdom|uk|england|ireland|"
    r"europe|european|eu|emea|"
    r"latam|latin america|americas|north america|germany|france|spain|portugal|netherlands|poland|italy|"
    r"switzerland|sweden|denmark|norway|finland|australia|new zealand|brazil|mexico|argentina|colombia|"
    r"israel|japan|singapore|philippines|south africa|nigeria|kenya|dach|nordics|benelux|cet|"
    r"new york|san francisco|seattle|austin|boston|chicago|denver|los angeles|toronto|london|berlin|"
    r"amsterdam|paris|dublin|madrid|barcelona|lisbon)(?![a-z])", re.I)
NOT_REMOTE_TEXT = re.compile(
    r"\b(hybrid|in[- ]office|on[- ]?site|onsite|must be based in|must reside in|must live in|must be located in|"
    r"based in the (us|u\.s\.|united states|uk)|us[- ]based|authori[sz]ed to work in the (us|u\.s\.|united states|uk)|"
    r"commuting distance|relocate to|days a week in (the|our) office|in our (\w+ )?office)\b", re.I)
US_HOURS = re.compile(r"\b(est|pst|pacific time|eastern time|us time ?zones?|us business hours)\b", re.I)
JUNIOR = re.compile(r"\b(intern|junior|associate|coordinator|assistant|entry[- ]level|trainee|analyst|specialist|representative)\b", re.I)


def env_key():
    for line in open(os.path.join(BASE, ".env"), encoding="utf-8"):
        if line.startswith("SERPER_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("SERPER_API_KEY missing from .env")


def http(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def search(key, q, page=1):
    # free Serper accounts allow 10 results per request, so page through (1 credit per page)
    body = json.dumps({"q": q, "tbs": "qdr:w", "num": 10, "page": page}).encode()
    return json.loads(http("https://google.serper.dev/search", body,
                           {"X-API-KEY": key, "Content-Type": "application/json"}))


def strip_html(s):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")))


def json_ld(page):
    """Return the first schema.org JobPosting found in the page, or {}."""
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for it in items:
            if isinstance(it, dict) and it.get("@type") in ("JobPosting", ["JobPosting"]):
                return it
    return {}


def place_names(v):
    """Flatten schema.org location structures into text."""
    out = []
    for x in (v if isinstance(v, list) else [v]):
        if isinstance(x, dict):
            addr = x.get("address", x)
            if isinstance(addr, dict):
                out += [str(addr.get(k, "")) for k in ("addressLocality", "addressRegion", "addressCountry", "name")]
            out.append(str(x.get("name", "")))
        elif x:
            out.append(str(x))
    return " ".join(o for o in out if o and o != "None")


ashby_cache = {}


def job_details(url):
    """Collect title, company, date, remote flag, location text and description for one job."""
    d = {"title": "", "company": "", "posted": 0, "remote": None, "location": "", "text": "", "salary_max": 0}
    u = urllib.parse.urlparse(url)
    parts = [p for p in u.path.split("/") if p]
    try:
        if "greenhouse.io" in u.netloc and "jobs" in parts:
            token, job_id = parts[parts.index("jobs") - 1], parts[parts.index("jobs") + 1]
            j = json.loads(http(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{job_id}?pay_transparency=true"))
            d.update(title=j.get("title", ""), company=token, location=(j.get("location") or {}).get("name", ""),
                     text=strip_html(html.unescape(j.get("content", ""))))
            ts = j.get("first_published") or j.get("updated_at")
            if ts:
                d["posted"] = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            for p in j.get("pay_input_ranges") or []:
                d["salary_max"] = max(d["salary_max"], (p.get("max_cents") or 0) / 100)
            return d
        if "lever.co" in u.netloc and len(parts) >= 2:
            j = json.loads(http(f"https://api.lever.co/v0/postings/{parts[0]}/{parts[1]}"))
            cats = j.get("categories") or {}
            d.update(title=j.get("text", ""), company=parts[0],
                     location=" ".join([cats.get("location", "")] + (cats.get("allLocations") or [])),
                     text=j.get("descriptionPlain", "") + " " + " ".join(
                         strip_html(x.get("content", "")) for x in j.get("lists") or []) + " " + j.get("additionalPlain", ""),
                     posted=(j.get("createdAt") or 0) / 1000)
            wt = (j.get("workplaceType") or "").lower()
            d["remote"] = True if wt == "remote" else (False if wt in ("hybrid", "onsite", "on-site") else None)
            d["salary_max"] = ((j.get("salaryRange") or {}).get("max") or 0)
            return d
        if "ashbyhq.com" in u.netloc and len(parts) >= 2:
            org, job_id = parts[0], parts[1]
            if org not in ashby_cache:
                ashby_cache[org] = json.loads(http(
                    f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true")).get("jobs", [])
                time.sleep(0.5)
            j = next((x for x in ashby_cache[org] if x.get("id") == job_id), None)
            if j:
                locs = [j.get("location", "")] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
                d.update(title=j.get("title", ""), company=org, location=" ".join(locs),
                         text=j.get("descriptionPlain", ""))
                wt = (j.get("workplaceType") or "").lower()
                d["remote"] = True if (j.get("isRemote") and wt in ("", "remote")) else (
                    False if wt in ("hybrid", "onsite") else None)
                if j.get("publishedAt"):
                    d["posted"] = datetime.fromisoformat(j["publishedAt"].replace("Z", "+00:00")).timestamp()
                comp = str(j.get("compensation") or "")
                d["salary_max"] = max([int(n.replace(",", "")) for n in re.findall(r"\$\s?(\d{2,3},\d{3})", comp)] or [0])
                return d
    except (urllib.error.URLError, ValueError, KeyError, IndexError, TimeoutError):
        pass  # fall back to the page itself

    # every other board (and fallbacks): read the page's schema.org JobPosting
    try:
        page = http(url)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    j = json_ld(page)
    org = j.get("hiringOrganization") or {}
    d.update(title=strip_html(j.get("title", "")), company=org.get("name", "") if isinstance(org, dict) else str(org),
             location=place_names(j.get("jobLocation")) + " " + place_names(j.get("applicantLocationRequirements")),
             text=strip_html(j.get("description", "")) or strip_html(page)[:20000])
    if j.get("jobLocationType") == "TELECOMMUTE":
        d["remote"] = True
    if j.get("datePosted"):
        try:
            d["posted"] = datetime.fromisoformat(j["datePosted"][:19]).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            pass
    return d


def verdict(d, search_title):
    title = d["title"] or search_title
    if JUNIOR.search(title):
        return False, "junior title"
    if d["remote"] is False:
        return False, "ATS says hybrid or on-site"
    place = f'{d["location"]} {title}'
    if LOCKED_PLACE.search(place) and not OK_PLACE.search(place):
        return False, f'location locked: {LOCKED_PLACE.search(place).group(0)}'
    m = NOT_REMOTE_TEXT.search(d["text"])
    if m:
        return False, f'text says: {m.group(0)}'
    if d["remote"] is None and not re.search(r"\bremote\b", f'{place} {d["text"][:3000]}', re.I):
        return False, "no remote signal"
    where = "india/apac named" if re.search(r"\b(india|apac|asia)\b", place, re.I) else (
        "worldwide" if OK_PLACE.search(place) else "location not stated, check")
    reason = f'remote: {"yes" if d["remote"] else "text"}; location: {where}'
    if US_HOURS.search(d["text"]):
        reason += "; flag: US hours mentioned"
    return True, reason


def main():
    key = env_key()
    today = date.today().isoformat()
    # skip every link already in the queue or already checked in an earlier run (kept or dropped)
    cached = os.path.join(RAW, f"serper-{today}.json")
    seen = set()
    for name in ("seen-jobs.txt",) if os.path.exists(cached) else ("seen-jobs.txt", "seen-ats.txt"):
        path = os.path.join(BASE, name)
        if os.path.exists(path):
            seen |= set(open(path, encoding="utf-8").read().split())

    results, credits = [], 0
    if os.path.exists(cached):
        # already searched today: re-check those results without spending credits
        results = json.load(open(cached, encoding="utf-8"))
        print(f"reusing {len(results)} results from {cached}, 0 credits")
    for bundle in ([] if results else SITE_BUNDLES):
        domain = bundle[0] if len(bundle) == 1 else " + ".join(bundle)
        for group, titles in GROUPS.items():
            sites = " OR ".join(f"site:{b}" for b in bundle)
            q = f'({sites}) ({" OR ".join(f"intitle:{json.dumps(t)}" for t in titles)}) remote'
            hits = []
            for page in range(1, MAX_PAGES + 1):
                try:
                    data = search(key, q, page)
                except urllib.error.HTTPError as e:
                    print(f"search failed {domain}/{group} page {page}: {e.code}")
                    break
                credits += data.get("credits", 1)
                batch = data.get("organic", [])
                hits += batch
                fresh = [h for h in batch if h["link"].split("?")[0].rstrip("/") not in seen]
                if len(batch) < 10 or not fresh:  # stop paging once a page holds nothing new
                    break
                time.sleep(0.5)
            for h in hits:
                results.append({"domain": domain, "group": group, "title": h.get("title", ""), "link": h["link"]})
            print(f"{domain:30} {group:9} {len(hits)} results", flush=True)
            time.sleep(0.5)
    if credits:
        json.dump(results, open(cached, "w", encoding="utf-8"), indent=1)

    checked, kept, done = [], [], set()
    for r in results:
        link = r["link"].split("?")[0].rstrip("/")
        if link in done or link in seen:
            continue
        done.add(link)
        d = job_details(link)
        time.sleep(0.4)
        if not d:
            checked.append({**r, "link": link, "keep": "no", "reason": "page unreachable"})
            continue
        ok, reason = verdict(d, r["title"])
        checked.append({**r, "link": link, "keep": "yes" if ok else "no", "reason": reason})
        if ok:
            # no company in the job data: take it from the board URL (e.g. apply.workable.com/<company>/j/...)
            company = d["company"] or urllib.parse.urlparse(link).path.strip("/").split("/")[0] or r["title"]
            kept.append({"query": f'ats:{r["domain"]}', "title": d["title"] or r["title"],
                         "companyName": company.replace("-", " ").title() if company.islower() else company,
                         "companySlug": re.sub(r"[^a-z0-9]+", "-", company.lower()), "employmentType": "Full Time",
                         "seniority": "", "minSalary": "", "maxSalary": d["salary_max"] or "",
                         "currency": "USD" if d["salary_max"] else "", "salaryPeriod": "annual" if d["salary_max"] else "",
                         "locationRestrictions": "" if "worldwide" in reason else (d["location"].strip()[:120] or "not stated, check"),
                         "parentCategories": reason, "pubDate": int(d["posted"] or time.time()),
                         "expiryDate": "", "applicationLink": link, "guid": link})

    seen_ats = os.path.join(BASE, "seen-ats.txt")
    prior = set(open(seen_ats, encoding="utf-8").read().split()) if os.path.exists(seen_ats) else set()
    open(seen_ats, "w", encoding="utf-8").write("\n".join(sorted(prior | done)))
    with open(os.path.join(RAW, "ats-checked.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["domain", "group", "title", "link", "keep", "reason"])
        w.writeheader()
        w.writerows(checked)
    with open(os.path.join(RAW, "ats-jobs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(kept)
    from collections import Counter
    print(f"{len(results)} results, {len(done)} checked, {len(kept)} kept; Serper credits used: {credits}")
    print(Counter(c["reason"].split(":")[0] for c in checked if c["keep"] == "no").most_common(8))


if __name__ == "__main__":
    main()
