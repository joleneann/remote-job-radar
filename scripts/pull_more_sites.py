"""Read more job sites, including freelance ones. Free, no login. Only pages each site's robots.txt allows,
about one request a second per site; a site that answers with a block is left alone.

Usage: python scripts/pull_more_sites.py <site>      sites: see SITES at the bottom
Writes raw/boards-<site>.jsonl in the same shape as the company board readers, which judge.py picks up.
"""
import email.utils, gzip, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

import config
import rules
from pull_company_boards import RAW, row, wanted

UA = {"User-Agent": "Mozilla/5.0 (remote-job-radar)", "Accept-Encoding": "gzip"}
# Freelance projects that are plainly another trade
GIG_DROP = re.compile(r"virtual assistant|data entry|telemarket|cold call|appointment sett|developer|programmer|video edit|logo|graphic|illustrat|animat|"
                      r"translator|intern\b|web ?site (design|build)|\bapp (build|dev)", re.I)
CONTRACT = re.compile(r"contract|freelanc|fractional|part.?time|consultant|interim|temporary", re.I)
blocked, listed = [], []      # listed: anything the site showed, so "no match today" is not mistaken for "broken"


def gig(title):
    return bool(title) and not GIG_DROP.search(title) and not rules.plainly_other_work(title)


def fetch(url, tries=3):
    for n in range(tries):
        time.sleep(1)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                b = r.read()
                return (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429) or e.code < 500:
                if e.code != 404:
                    blocked.append(f"{e.code} {url}")
                return ""
        except Exception:
            pass
        time.sleep(3 * (n + 1))
    blocked.append(f"no answer {url}")
    return ""


def text_of(t):
    t = re.sub(r"<(script|style|svg|nav|footer|header)\b.*?</\1>", " ", t, flags=re.S | re.I)
    return config.plain_text(t)


def posting(t):
    """The page's schema.org JobPosting, if it has one."""
    for b in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", t, re.S):
        try:
            d = json.loads(b, strict=False)
        except ValueError:
            continue
        for x in d if isinstance(d, list) else d.get("@graph", [d]):
            if isinstance(x, dict) and x.get("@type") == "JobPosting":
                return x
    return {}


def aslist(x):
    return x if isinstance(x, list) else [x] if x else []


def ld_row(site, url, d, title="", contract=False):
    names = [str((c or {}).get("name") if isinstance(c, dict) else c) for c in aslist(d.get("applicantLocationRequirements"))]
    if any(n.lower() in ("any", "worldwide", "anywhere") for n in names) or len(names) > 100:
        loc = "Worldwide"
    elif "IN" in names or "India" in names:
        loc = f"India (one of {len(names)} countries listed)"
    elif names:
        loc = "Remote: " + ", ".join(names[:12])
    else:
        places = [(p.get("address") or {}) for p in aslist(d.get("jobLocation")) if isinstance(p, dict)]
        places = [a if isinstance(a, str) else " ".join(filter(None, [a.get("addressLocality"), str(a.get("addressCountry") or "")])) for a in places]
        loc = "Remote" + (" / " + " / ".join(filter(None, places[:6])) if any(places) else "")
    s = d.get("baseSalary") or {}
    v = s.get("value") if isinstance(s, dict) else None
    pay = ""
    if isinstance(v, dict) and (v.get("minValue") or v.get("maxValue") or v.get("value")):
        lo, hi = v.get("minValue") or v.get("value"), v.get("maxValue") or v.get("value") or v.get("minValue")
        pay = f"{s.get('currency')} {lo}-{hi} {(v.get('unitText') or '').lower()}"
    kind = " ".join(map(str, aslist(d.get("employmentType"))))
    org = d.get("hiringOrganization")
    r = row(site, "", (org.get("name") if isinstance(org, dict) else org) or site, title or html.unescape(d.get("title") or ""), loc, url,
            str(d.get("datePosted") or ""), d.get("description"), pay)
    r["contract"] = contract or bool(CONTRACT.search(kind.replace("_", " ") + " " + r["title"]))
    return r


def known(site):
    """Ads already opened on an earlier day, so they are not downloaded again."""
    p = os.path.join(RAW, f"boards-{site}.jsonl")
    return {x["url"]: x for x in map(json.loads, open(p, encoding="utf-8"))} if os.path.exists(p) else {}


def crawl(site, pages, link, base, want=wanted, contract=False):
    """List pages -> links with a title -> each ad's own page."""
    old, found = known(site), {}
    for p in pages:
        t = fetch(p)
        n = len(found)
        listed.extend(t[:1])
        for m in re.finditer(link, t, re.S):
            title = config.plain_text(m["title"]) if "title" in m.groupdict() else ""
            found.setdefault(base + html.unescape(m["url"]), title)
        if blocked and len(blocked) > 3:
            break
        print(site, p, len(found) - n, "new links", flush=True)
    picks = [(u, t) for u, t in found.items() if want(t or re.sub(r"[-_/]", " ", u.rsplit("/", 1)[-1]))]
    out = []
    for u, title in picks:
        if u in old:
            out.append(old[u])
            continue
        t = fetch(u)
        if not t:
            continue
        d = posting(t)
        if d:
            out.append(ld_row(site, u, d, contract=contract))
        else:
            r = row(site, "", site, title or u, "Remote", u, "", text_of(t))
            r["contract"] = contract or bool(CONTRACT.search(title))
            out.append(r)
    print(f"{site}: {len(found)} ads listed, {len(picks)} with a matching title, {len(out)} read")
    return out


def rss(site, urls, want=wanted, split=None):
    out = {}
    for u in urls:
        for it in fetch(u).split("<item>")[1:]:
            g = lambda tag: html.unescape((re.search(rf"<{tag}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>", it, re.S) or ["", ""])[1]).strip()
            title, company = html.unescape(g("title")), ""
            if split and split in title:
                title, company = title.rsplit(split, 1)
            if not want(title):
                continue
            body = g("content:encoded") or g("description")
            who = re.split(r"<br>|⚲", html.unescape(g("dc:creator")))
            loc = config.plain_text(who[-1]) if len(who) > 1 else (re.search(r"Location: (.*)", body) or ["", "Remote"])[1]
            try:
                day = email.utils.parsedate_to_datetime(g("pubDate")).strftime("%Y-%m-%d")
            except Exception:
                day = ""
            r = row(site, "", company or config.plain_text(who[0]) or site, title, loc, g("link"), day, body)
            r["contract"] = bool(CONTRACT.search(title))
            out[r["url"]] = r
    return list(out.values())


# ---------------------------------------------------------------- one function per site

def dynamite():
    cats = ["marketing", "paid-ads", "seo", "community-manager", "product", "management-operations", "customer-support", "writing-editing",
            "e-commerce", "business-development"]
    return crawl("dynamitejobs", ["https://dynamitejobs.com/remote-jobs", "https://dynamitejobs.com/remote-jobs/remote-marketing-jobs"]
                 + [f"https://dynamitejobs.com/category/remote-{c}-jobs" for c in cats],
                 r'<a href="(?P<url>/company/[^"/]+/remote-job/[^"?#]+)"[^>]*>(?P<title>.*?)</a>', "https://dynamitejobs.com")


def wellfound():
    old, found = known("wellfound"), {}
    roles = ["growth-marketer", "marketing-manager", "growth-hacker", "demand-generation-manager", "digital-marketing", "seo-manager", "brand-director"]
    pages = [f"https://wellfound.com/role/r/{r}" + (f"?page={n}" if n > 1 else "") for r in roles for n in (1, 2, 3)]
    pages += [f"https://wellfound.com/role/l/{r}/{p}" for r in ("marketing-manager", "growth-marketer") for p in ("india", "asia", "earth")]
    for p in pages:
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', fetch(p), re.S)
        if len(blocked) > 3:
            break
        if not m:
            continue
        stack = [json.loads(m[1])]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if x.get("__typename") == "JobListingSearchResult":
                    found[x["id"]] = x
                stack += [v for v in x.values() if isinstance(v, (dict, list))]
            elif isinstance(x, list):
                stack += [v for v in x if isinstance(v, (dict, list))]
    out = []
    for x in found.values():
        ok = x.get("acceptedRemoteLocationNames") or []
        if not x.get("remote") or not wanted(x["title"]):
            continue
        url = f"https://wellfound.com/jobs/{x['id']}-{x['slug']}"
        loc = ("Remote: " + ", ".join(ok)) if ok else "Remote"
        if url in old:
            out.append(old[url])
            continue
        r = ld_row("wellfound", url, posting(fetch(url)), x["title"], contract=(x.get("jobType") or "") in ("contract", "part-time", "cofounder"))
        r["location"], r["pay"] = loc, x.get("compensation") or r["pay"]
        r["posted"] = r["posted"] or time.strftime("%Y-%m-%d", time.gmtime(x.get("liveStartAt") or 0))
        out.append(r)
    print(f"wellfound: {len(found)} ads listed, {len(out)} read")
    return out


def dailyremote():
    return crawl("dailyremote", [f"https://dailyremote.com/remote-marketing-jobs?page={n}" for n in range(1, 13)],
                 r'"url":\s*"https://dailyremote\.com(?P<url>/remote-job/[^"]+)",\s*"name":\s*"(?P<title>[^"]+)"', "https://dailyremote.com")


def cryptojobslist():
    return crawl("cryptojobslist", [f"https://cryptojobslist.com/{c}" for c in ("marketing", "community", "growth", "product-marketing", "business-development")],
                 r'cjl-job-title"><a href="(?P<url>https://cryptojobslist\.com/jobs/[^"?#]+)"[^>]*>(?P<title>.*?)</a>', "")


def peopleperhour():
    return crawl("peopleperhour", [f"https://www.peopleperhour.com/freelance-{c}-jobs" + (f"?page={n}" if n > 1 else "")
                                   for c in ("digital-marketing", "marketing-branding-sales") for n in (1, 2, 3)],
                 r'href="(?P<url>https://www\.peopleperhour\.com/freelance-jobs/[^"?#]+-\d+)"[^>]*>(?P<title>.*?)</a>', "", gig, True)


def braintrust():
    out = crawl("braintrust", ["https://app.usebraintrust.com/jobs/"] + [f"https://app.usebraintrust.com/jobs/?page={n}" for n in range(2, 7)],
                r'<a href="(?P<url>/jobs/\d+)"[^>]*job-title[^>]*>(?P<title>.*?)</a>', "https://app.usebraintrust.com",
                lambda t: wanted(t) or gig(t), True)
    for r in out:
        t = r["text"]
        r["location"] = "Remote: " + (re.search(r"\bLocation (.{2,80}?) Time ?zone", t) or ["", "not stated"])[1]
        r["pay"] = (re.search(r"\bRate (\$[\d,.k]+ ?[–-]? ?\$?[\d,.k]*/\w+)", t) or ["", ""])[1].replace("/hr", " hour")
        r["company"] = "Braintrust client"
    return out


def guru():
    out, old = [], known("guru")
    for n in range(1, 6):
        t = fetch("https://www.guru.com/d/jobs/c/sales-marketing/" + (f"pg/{n}/" if n > 1 else ""))
        for c in re.split(r'<div class="record jobRecord"', t)[1:]:
            listed.append(c[:20])
            m = re.search(r'href="(/jobs/[^"&?]+/\d+)[^"]*"[^>]*>(.*?)</a>', c, re.S)
            if not m:
                continue
            title, card = config.plain_text(m[2]), text_of(c)
            pay = (re.search(r"(Hourly|Fixed Price) \| ([^|]{2,40}?) \|", card) or ["", "", ""])
            top = max([float(x.replace(",", "")) * (1000 if k else 1) for x, k in re.findall(r"\$([\d,.]*\d)(k?)", pay[2])] or [0])
            if not gig(title):
                continue
            url = "https://www.guru.com" + m[1]
            r = old.get(url) or row("guru", "", "Guru client", title, "Remote", url, "", text_of(fetch(url)), f"{pay[1]} {pay[2]}".strip().replace("Hourly", "per hour"))
            r["contract"] = True
            out.append(r)
    print(f"guru: {len(out)} matching projects")
    return list({r["url"]: r for r in out}.values())


def freelancer():
    out = {}
    for q in ("growth marketing", "product marketing", "go to market strategy", "fractional marketing", "SEO strategy", "lifecycle email marketing",
              "HubSpot", "content strategy", "marketing strategy"):
        t = fetch("https://www.freelancer.com/api/projects/0.1/projects/active/?" + urllib.parse.urlencode(
            {"query": q, "limit": 50, "full_description": "true", "sort_field": "time_updated"}))
        for j in (json.loads(t)["result"]["projects"] if t else []):
            b, rate = j.get("budget") or {}, (j.get("currency") or {}).get("exchange_rate") or 1
            listed.append(j["id"])
            top, hourly = (b.get("maximum") or b.get("minimum") or 0) * rate, j.get("type") == "hourly"
            if not gig(j["title"]) or not (j.get("currency") or {}).get("code"):
                continue
            pay = f"{j['currency']['code']} {b.get('minimum')}-{b.get('maximum')} {'hour' if hourly else 'fixed price'}"
            r = row("freelancer", "", "Freelancer.com client", j["title"], "Worldwide", "https://www.freelancer.com/projects/" + j["seo_url"],
                    time.strftime("%Y-%m-%d", time.gmtime(j.get("submitdate") or 0)), j.get("description") or j.get("preview_description"), pay)
            r["contract"] = True
            out[r["url"]] = r
    print(f"freelancer: {len(out)} matching projects")
    return list(out.values())


def exitfive():
    out, n = [], 0
    for page in range(1, 6):
        t = fetch("https://jobs.exitfive.com/api/jobs?" + urllib.parse.urlencode(
            {"company": "all", **{k: "[]" for k in ("jobtype", "category", "secondary_category", "tags", "city", "state", "country")},
             "remote_ok": "false", "remote_only": "false", "salary_timeframe": "", "salary_min": "", "salary_max": "", "keyword": "",
             "custom_fields": "{}", "limit": 30, "page": page, "sortby": "newest"}))
        jobs = (json.loads(t).get("jobs") if t else []) or []
        n += len(jobs)
        listed.extend(jobs[:1])
        for j in jobs:
            if not wanted(j.get("title") or "") or not (j.get("remote_ok") or j.get("remote_only") or "remote" in str(j.get("location_name")).lower()):
                continue
            c = j.get("company")
            r = row("exitfive", "", (c.get("name") if isinstance(c, dict) else c) or j.get("company_name"), j["title"], "Remote " + (j.get("location_name") or ""),
                    j.get("apply_url") or f"https://jobs.exitfive.com/job/{j['id']}-{j['slug']}", str(j.get("published_at") or j.get("created_at") or ""), j.get("description_html"))
            r["contract"] = bool(CONTRACT.search(str(j.get("jobtype") or "") + j["title"]))
            out.append(r)
        if len(jobs) < 30:
            break
    print(f"exitfive: {n} ads, {len(out)} match")
    return out


def workatastartup():
    out = {}
    for role in ("marketing", "operations", "product", "sales", "support"):
        m = re.search(r'data-page="([^"]+)"', fetch(f"https://www.workatastartup.com/jobs?role={role}&remote=only"))
        for j in (json.loads(html.unescape(m[1]))["props"].get("jobs") or []) if m else []:
            if not wanted(j["title"]):
                continue
            url = f"https://www.workatastartup.com/jobs/{j['id']}"
            m2 = re.search(r'data-page="([^"]+)"', fetch(url))
            full = (json.loads(html.unescape(m2[1]))["props"].get("job") or {}) if m2 else {}
            visa = full.get("sponsorsVisa") or ""          # "US citizenship/visa not required" or a US-only line
            r = row("workatastartup", "", j.get("companyName"), j["title"], "Remote / " + (j.get("location") or ""), url, "",
                    (full.get("descriptionHtml") or "") + (f" Visa line on the ad: {visa}." if visa else ""), j.get("salary") or "")
            r["contract"] = bool(CONTRACT.search((j.get("jobType") or "") + j["title"]))
            out[url] = r
    print(f"workatastartup: {len(out)} match")
    return list(out.values())


def builtin():
    return crawl("builtin", [f"https://builtin.com/jobs/remote/marketing?page={n}" for n in range(1, 9)],
                 r'<a href="(?P<url>/job/[^"?#]+)"[^>]*job-card-title[^>]*>(?P<title>.*?)</a>', "https://builtin.com")


def wwrcontract():
    return crawl("wwrcontract", ["https://weworkremotely.com/remote-contract-jobs"], r'href="(?P<url>/remote-jobs/[^"?#]+)"', "https://weworkremotely.com",
                 lambda t: gig(t) or wanted(t), True)


def feeds():
    out = rss("jobspresso", ["https://jobspresso.co/?feed=job_feed"])
    out += rss("nodesk", [f"https://nodesk.co/remote-jobs/{c}index.xml" for c in ("", "marketing/", "customer-success/", "operations/", "product/")], split=" at ")
    out += rss("cryptocurrencyjobs", ["https://cryptocurrencyjobs.co/index.xml"], split=" at ")
    out += rss("superpath", ["https://jobs.superpath.co/api/rss.xml"], want=lambda t: wanted(t) or re.search(r"content|seo|editor", t, re.I), split=" @ ")
    print(f"feeds: {len(out)} match")
    return out


SITES = {f.__name__: f for f in (dynamite, wellfound, dailyremote, cryptojobslist, peopleperhour, braintrust, guru, freelancer, exitfive,
                                 workatastartup, builtin, wwrcontract, feeds)}
FILES = {"dynamite": "dynamitejobs"}

if __name__ == "__main__":
    name = sys.argv[1]
    rows = [r for r in SITES[name]() if r["title"]]
    p = os.path.join(RAW, f"boards-{FILES.get(name, name)}.jsonl")
    if blocked:
        print("not answered:", len(blocked), blocked[:4])
    if not rows and not listed:
        sys.exit(f"{name}: nothing read, the site changed or refused")      # keeps yesterday's file, shows as FAILED
    open(p, "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)
    print(len(rows), "written; with text", sum(len(r["text"]) > 300 for r in rows))
