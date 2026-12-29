"""Read one job's own page on its hiring system: title, place, remote field, dates and full text."""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

import config

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) remote-job-radar"}


def http(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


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
        if "myworkdayjobs.com" in u.netloc and "job" in parts:
            # public URL: <tenant>.wdN.myworkdayjobs.com/[en-US/]<site>/job/<location>/<title_id>
            tenant = u.netloc.split(".")[0]
            rest = parts[1:] if re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]) else parts
            site, job_path = rest[0], "/".join(rest[rest.index("job"):])
            j = json.loads(http(f"https://{u.netloc}/wday/cxs/{tenant}/{site}/{job_path}")).get("jobPostingInfo", {})
            locs = [j.get("location", "")] + list(j.get("additionalLocations") or []) + \
                   [(j.get("country") or {}).get("descriptor", "")]
            d.update(title=j.get("title", ""), company=tenant, location=" ".join(l for l in locs if l),
                     text=strip_html(j.get("jobDescription", "")))
            rt = (j.get("remoteType") or "").lower()
            d["remote"] = True if rt == "remote" else (False if rt in ("onsite", "hybrid", "flex") else None)
            if j.get("startDate"):
                d["posted"] = datetime.fromisoformat(j["startDate"]).replace(tzinfo=timezone.utc).timestamp()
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
