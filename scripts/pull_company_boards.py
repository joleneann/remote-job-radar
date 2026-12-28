"""Read thousands of companies' job boards directly (Greenhouse, Lever, Ashby), any posting date,
plus Workable's own job search and Hacker News "Who is hiring". Free: no search credits.

Company list: data/<board>.json (from github.com/Feashliaa/job-board-aggregator, MIT licence)
plus any company board link found in earlier runs or in data/extra-boards.txt (one URL per line).
Titles are matched with config.py. Location is NOT judged here: every remote or unstated job is
written with its full text to raw/company-boards.jsonl.

Usage: python scripts/pull_company_boards.py greenhouse|lever|ashby|workable|hn
"""
import glob, gzip, html, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

import config

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
UA = {"User-Agent": "Mozilla/5.0 (remote-job-radar)", "Accept-Encoding": "gzip"}
OFFICE = re.compile(r"hybrid|on-?site|in[- ]office", re.I)
WIDE = re.compile(r"customer (success|experience|marketing|education)|partnerships?|partner marketing|\bplg\b|product.led|"
                  r"content (lead|director|strategy|marketing)|head of content|(commercial|business) operations", re.I)
SENIOR = re.compile(r"\b(head|director|vp|vice president|lead|principal|chief|senior|sr|manager)\b", re.I)


PAUSE = {}          # host -> time before which nobody asks again
RATE = {"boards-api.greenhouse.io": 0.12}   # seconds between requests to a host, across all threads
NEXT, LOCK = {}, threading.Lock()


def wait_turn(host):
    with LOCK:
        t = max(time.time(), PAUSE.get(host, 0), NEXT.get(host, 0))
        NEXT[host] = t + RATE.get(host, 0)
    time.sleep(max(0, t - time.time()))


def get(url, data=None, tries=6):
    host = urllib.parse.urlparse(url).netloc
    for n in range(tries):
        wait_turn(host)
        try:
            h = dict(UA, **({"Content-Type": "application/json"} if data else {}))
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=25) as r:
                b = r.read()
                return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503):
                return None
            if e.code == 429:       # asked too fast: the whole host waits, then this request is tried again
                PAUSE[host] = time.time() + min(60, int(e.headers.get("Retry-After") or 10 * (n + 1)))
            else:
                time.sleep(3 * (n + 1))
        except Exception:
            time.sleep(1)
    return "failed"


def wanted(title):
    if config.title_dropped(title):
        return False
    if re.search(r"product (manager|lead|owner)|group product", title, re.I):
        return bool(config.PRODUCT_TITLE_OK_RE.search(title))
    return bool(config.TITLE_KEEP_RE.search(title)) or bool(WIDE.search(title) and SENIOR.search(title))


def slugs(kind):
    out = json.load(open(os.path.join(BASE, "data", kind + ".json"), encoding="utf-8"))
    pat = {"greenhouse": r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/([A-Za-z0-9_-]+)",
           "lever": r"jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9._-]+)", "ashby": r"jobs\.ashbyhq\.com/([A-Za-z0-9._%-]+)"}[kind]
    for p in ["seen-ats.txt", "seen-jobs.txt", "found-dates.json", "data/extra-boards.txt"]:
        p = os.path.join(BASE, p)
        if os.path.exists(p):
            out += re.findall(pat, open(p, encoding="utf-8").read())
    return sorted({s.lower() if kind != "ashby" else s for s in out if s not in ("embed", "jobs")})


def row(kind, slug, company, title, loc, url, posted, text, pay=""):
    return dict(source=kind, slug=slug, company=company or slug, title=title.strip(), location=loc, url=url,
                posted=(posted or "")[:10], pay=pay, text=config.plain_text(text))


def greenhouse(s):
    d = get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs")
    if not isinstance(d, dict):
        return d
    out = []
    for j in d.get("jobs", []):
        if not wanted(j["title"]):
            continue
        loc = (j.get("location") or {}).get("name") or ""
        meta = " ".join(str(m.get("value")) for m in j.get("metadata") or [] if m.get("value"))
        if OFFICE.search(loc) and "remote" not in loc.lower():
            continue
        # a plain office city with no remote signal in location, title or metadata is an office job
        if not re.search(r"remote|anywhere|global|worldwide|distributed|india|apac|asia|home", f"{loc} {j['title']} {meta}", re.I) \
                and config.BLOCKED_RE.search(loc):
            continue
        f = get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs/{j['id']}?pay_transparency=true")
        if not isinstance(f, dict):
            continue
        pay = "; ".join(f"{p.get('currency_type')} {(p.get('min_cents') or 0)//100}-{(p.get('max_cents') or 0)//100}"
                        for p in f.get("pay_input_ranges") or [])
        offices = " / ".join(o.get("name") or "" for o in f.get("offices") or [])
        out.append(row("greenhouse", s, j.get("company_name"), j["title"], f"{loc} [{offices}]" if offices else loc,
                       j["absolute_url"], j.get("first_published") or j.get("updated_at"), f.get("content"), pay))
    return out


def lever(s):
    d = get(f"https://api.lever.co/v0/postings/{s}?mode=json")
    if d is None:
        d = get(f"https://api.eu.lever.co/v0/postings/{s}?mode=json")
    if not isinstance(d, list):
        return d
    out = []
    for j in d:
        if not wanted(j.get("text", "")) or (j.get("workplaceType") or "").lower() in ("hybrid", "onsite", "on-site"):
            continue
        c = j.get("categories") or {}
        sr = j.get("salaryRange") or {}
        text = " ".join([j.get("description", "")] + [x.get("text", "") + " " + x.get("content", "") for x in j.get("lists") or []]
                        + [j.get("additional", ""), j.get("salaryDescription", "") or ""])
        out.append(row("lever", s, s, j["text"], " / ".join(dict.fromkeys(filter(None, [c.get("location")] + (c.get("allLocations") or [])
                       + [j.get("workplaceType"), "country " + j["country"] if j.get("country") else ""]))), j["hostedUrl"],
                       time.strftime("%Y-%m-%d", time.gmtime((j.get("createdAt") or 0) / 1000)), text,
                       f"{sr.get('currency')} {sr.get('min')}-{sr.get('max')} {sr.get('interval') or ''}" if sr else ""))
    return out


def ashby(s):
    d = get(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(urllib.parse.unquote(s))}?includeCompensation=true")
    if not isinstance(d, dict):
        return d
    out = []
    for j in d.get("jobs", []):
        wt = (j.get("workplaceType") or "").lower()
        where = " ".join([str(j.get("location"))] + [str(x.get("location")) for x in j.get("secondaryLocations") or []])
        # many companies leave the remote flag blank: then the location or the ad itself has to say it
        blank = j.get("isRemote") is None and not wt and re.search(r"\bremote\b|anywhere|work from home", j.get("descriptionPlain") or "", re.I)
        if not wanted(j.get("title", "")) or wt in ("hybrid", "onsite") or not (
                j.get("isRemote") or wt == "remote" or blank or re.search(r"remote|india|apac|asia|global|worldwide|anywhere", where, re.I)):
            continue
        c = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        locs = [j.get("location")] + [x.get("location") for x in j.get("secondaryLocations") or []]
        out.append(row("ashby", s, s, j["title"], " / ".join(dict.fromkeys(filter(None, locs))) + (f" [country {c}]" if c else ""),
                       j["jobUrl"], j.get("publishedAt"), j.get("descriptionHtml") or j.get("descriptionPlain"),
                       (j.get("compensation") or {}).get("compensationTierSummary") or ""))
    return out


def workable(q):
    out, token = [], ""
    for _ in range(12):
        d = get("https://jobs.workable.com/api/v1/jobs?" + urllib.parse.urlencode(
            {"query": q, "workplace": "remote", "location": config.HOME_COUNTRY, **({"pageToken": token} if token else {})}))
        if not isinstance(d, dict):
            break
        for j in d.get("jobs", []):
            if wanted(j["title"]):
                c = j.get("company") or {}
                out.append(row("workable", c.get("title", ""), c.get("title"), j["title"], " / ".join(j.get("locations") or [str(j.get("location") or "")]),
                               j.get("url") or "", j.get("created"), " ".join(str(j.get(k) or "") for k in ("description", "requirementsSection", "benefitsSection"))))
        token = d.get("nextPageToken")
        if not token:
            break
    return out


def hn(story):
    d = get(f"https://hn.algolia.com/api/v1/items/{story}")
    out = []
    for c in d.get("children", []) if isinstance(d, dict) else []:
        t = config.plain_text(c.get("text"))
        if re.search(r"remote", t[:600], re.I) and re.search(r"growth|marketing|go.to.market|\bgtm\b|revops|customer success", t, re.I):
            out.append(row("hn", c.get("author") or "", t[:60], t[:120], "", f"https://news.ycombinator.com/item?id={c['id']}", c.get("created_at"), t))
    return out


def main(kind):
    if kind == "hn":
        hits = get("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=9")["hits"]
        items = [h["objectID"] for h in hits if "Who is hiring" in h["title"]][:2]
    else:
        items = config.TITLES + ["marketing", "growth", "head of", "customer success", "partnerships", "community"] if kind == "workable" else slugs(kind)
    t0, rows, live, failed = time.time(), {}, 0, []
    out, donep = os.path.join(RAW, f"boards-{kind}.jsonl"), os.path.join(RAW, f"done-{kind}-{time.strftime('%Y-%m-%d')}.txt")
    done = set(open(donep, encoding="utf-8").read().split("\n")) if os.path.exists(donep) else set()
    if done and os.path.exists(out):
        rows = {x["url"]: x for x in map(json.loads, open(out, encoding="utf-8"))}
    items = [i for i in items if i not in done]
    save = open(out, "a" if done else "w", encoding="utf-8")
    donef = open(donep, "a", encoding="utf-8")
    with ThreadPoolExecutor({"workable": 3, "hn": 2, "greenhouse": 10, "lever": 10, "ashby": 10}[kind]) as ex:
        for n, (it, r) in enumerate(zip(items, ex.map(globals()[kind], items))):
            if r == "failed":
                failed.append(it)
            elif r is not None:
                live += 1
                fresh = {x["url"]: x for x in r if x["url"] not in rows}
                rows.update(fresh)
                save.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in fresh.values())
            if r != "failed":
                donef.write(it + "\n")
            if n % 200 == 0:
                save.flush(), donef.flush()
                print(kind, n, len(items), len(rows), "failed", len(failed), f"{time.time()-t0:.0f}s", flush=True)
    save.close(), donef.close()
    print(f"{kind}: {len(items)} checked, {live} live, {len(failed)} failed {failed[:5]}, {len(rows)} jobs, {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1])
