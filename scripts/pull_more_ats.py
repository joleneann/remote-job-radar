"""Read more hiring systems (ATS) directly: BambooHR, Join, Recruitee, Teamtailor, Breezy, Personio, Pinpoint,
SmartRecruiters, and Workable's own feed of every open job. Free, public endpoints, no login.

Company lists: data/<kind>.json. Titles are matched with config.py; location is judged later by judge.py.
Usage: python scripts/pull_more_ats.py bamboohr|join|recruitee|teamtailor|breezy|personio|pinpoint|smartrecruiters|workablefeed
Writes raw/boards-<kind>.jsonl. A company list is read once a day and picks up where it stopped.
Not covered: Workday and Rippling (they put a bot check on every request).
"""
import email.utils, gzip, html, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import config
import pull_company_boards as pcb
from pull_company_boards import BASE, RAW, get, place_team, row, wanted

UA = {"User-Agent": "Mozilla/5.0 (remote-job-radar)", "Accept-Encoding": "gzip"}
WORKERS = {"bamboohr": 20, "join": 4}
pcb.RATE["join.com"] = 0.25
pcb.RATE["api.smartrecruiters.com"] = 0.1


def raw_get(url):
    """Text for the systems that answer in XML. None = no such board, 'failed' = no answer."""
    for n in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                b = r.read()
                return (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                return None
            time.sleep(5)
        except Exception:
            time.sleep(1)
    return "failed"


def place(*parts):
    return " ".join(dict.fromkeys(str(p) for p in parts if p))


def bamboohr(s):
    d = get(f"https://{s}.bamboohr.com/careers/list", tries=2)
    if not isinstance(d, dict):
        return d
    out = []
    for j in d.get("result") or []:
        loc, ats = j.get("location") or {}, j.get("atsLocation") or {}
        where = place(loc.get("city"), loc.get("state"), ats.get("city"), ats.get("state"), ats.get("country"))
        # locationType: 0 office, 1 remote, 2 hybrid
        if not wanted(j.get("jobOpeningName") or "") or str(j.get("locationType")) == "2" or (str(j.get("locationType")) == "0" and not j.get("isRemote")):
            continue
        f = get(f"https://{s}.bamboohr.com/careers/{j['id']}/detail", tries=2)
        o = ((f or {}).get("result") or {}).get("jobOpening") or {} if isinstance(f, dict) else {}
        out.append(row("bamboohr", s, s, j["jobOpeningName"], place("Remote", where), f"https://{s}.bamboohr.com/careers/{j['id']}",
                       o.get("datePosted"), o.get("description"), o.get("compensation") or "", place_team(j.get("departmentLabel"))))
    return out


JOIN_Q = """query PublicJobsList($input: PublicJobsQueryInput!) { publicJobs(input: $input) { items { id title createdAt workplaceType
 remoteType remoteRegion { name } city { cityName countryName } country { name } company { name } } pageInfo { pageCount } } }"""


def join(c):
    slug, cid = c["slug"], c["id"]
    d = get("https://join.com/candidate-api/graphql", json.dumps({"operationName": "PublicJobsList", "query": JOIN_Q, "variables": {
        "input": {"companyId": cid, "paginationPage": {"page": 1, "pageSize": 100}, "filters": {}}}}).encode(), tries=3)
    if not isinstance(d, dict):
        return d
    out = []
    for j in ((d.get("data") or {}).get("publicJobs") or {}).get("items") or []:
        if j.get("workplaceType") != "REMOTE" or not wanted(j.get("title") or ""):
            continue
        url = f"https://join.com/companies/{slug}/{j['id']}"
        t = raw_get(url) or ""
        out.append(row("join", slug, (j.get("company") or {}).get("name"), j["title"], place("Remote", (j.get("remoteRegion") or {}).get("name"), (j.get("city") or {}).get("countryName"), (j.get("country") or {}).get("name")), url,
                       j.get("createdAt"), re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S)))
    return out


def recruitee(s):
    d = get(f"https://{s}.recruitee.com/api/offers/", tries=2)
    if not isinstance(d, dict):
        return d
    out = []
    for j in d.get("offers") or []:
        if not wanted(j.get("title") or "") or (j.get("hybrid") and not j.get("remote")) or not (j.get("remote") or re.search("remote", j.get("location") or "", re.I)):
            continue
        p = j.get("salary") or {}
        out.append(row("recruitee", s, j.get("company_name"), j["title"], place("Remote", j.get("location"), j.get("country")), j.get("careers_url"),
                       j.get("published_at") or j.get("created_at"), (j.get("description") or "") + " " + (j.get("requirements") or ""),
                       f"{p.get('currency')} {p.get('min')}-{p.get('max')} {p.get('period')}" if p.get("max") else "",
                       place_team(j.get("department"), (j.get("category_code") or "").replace("_", " "))))
    return out


def teamtailor(host):
    t = raw_get(f"https://{host}/jobs.rss")
    if t in (None, "failed") or "<rss" not in t:
        return t if t == "failed" else None
    out = []
    for it in t.split("<item>")[1:]:
        g = lambda tag: html.unescape((re.search(rf"<{tag}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>", it, re.S) or ["", ""])[1]).strip()
        if not wanted(html.unescape(g("title"))) or g("remoteStatus") not in ("fully", "temporary"):
            continue
        try:
            day = email.utils.parsedate_to_datetime(g("pubDate")).strftime("%Y-%m-%d")
        except Exception:
            day = ""
        cc = re.findall(r"<tt:country>(.*?)</tt:country>", it)
        out.append(row("teamtailor", host, config.plain_text((re.search(r"<title>(.*?)</title>", t) or ["", host])[1]), g("title"),
                       place("Remote", ", ".join(dict.fromkeys(cc))), g("link"), day, g("description"), team=place_team(g("tt:department"), g("tt:role"))))
    return out


def breezy(s):
    d = get(f"https://{s}.breezy.hr/json", tries=2)
    if not isinstance(d, list):
        return None if d != "failed" else d
    out = []
    for j in d:
        loc = j.get("location") or {}
        if not wanted(j.get("name") or "") or not loc.get("is_remote"):
            continue
        t = raw_get(j["url"]) or ""
        out.append(row("breezy", s, (j.get("company") or {}).get("name"), j["name"],
                       place("Remote", loc.get("name"), (loc.get("country") or {}).get("name"), "Worldwide" if "no location restrictions" in str((loc.get("remote_details") or {}).get("label")).lower() else ""), j["url"],
                       j.get("published_date"), re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S), j.get("salary") or "", place_team(j.get("department") if isinstance(j.get("department"), str) else "")))
    return out


def personio(host):
    t = raw_get(f"https://{host}/xml?language=en")
    if t in (None, "failed") or "<workzag-jobs" not in t:
        return t if t == "failed" else None
    out = []
    for p in ET.fromstring(t.encode("utf-8")).findall("position"):
        name, office = p.findtext("name") or "", place(p.findtext("office"), *[o.text for o in p.findall("additionalOffices/office")])
        body = " ".join((x.findtext("name") or "") + " " + (x.findtext("value") or "") for x in p.findall("jobDescriptions/jobDescription"))
        if wanted(name) and (re.search("remote", office + name, re.I) or re.search(r"(fully|100 ?%) remote|remote.first|work from anywhere", body, re.I)):
            out.append(row("personio", host, p.findtext("subcompany") or host.split(".")[0], name, place("Remote" if "remote" in office.lower() else "", office),
                           f"https://{host}/job/{p.findtext('id')}", p.findtext("createdAt"), body, team=place_team(p.findtext("department"), p.findtext("recruitingCategory"))))
    return out


def pinpoint(s):
    d = get(f"https://{s}.pinpointhq.com/postings.json", tries=2)
    if not isinstance(d, dict):
        return d
    out = []
    for j in d.get("data") or []:
        loc = j.get("location") or {}
        if wanted(j.get("title") or "") and "remote" in str(j.get("workplace_type") or loc.get("name")).lower():
            out.append(row("pinpoint", s, s, j["title"], place("Remote", loc.get("name"), loc.get("city")), j.get("url"), j.get("published_at") or "",
                           " ".join(str(j.get(k) or "") for k in ("description", "key_responsibilities", "skills_knowledge_expertise", "benefits")),
                           j.get("compensation") or "", place_team(((j.get("job") or {}).get("department") or {}).get("name"))))
    return out


def smartrecruiters(s):
    out, off = [], 0
    while off < 1000:
        d = get(f"https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=100&offset={off}", tries=3)
        if not isinstance(d, dict):
            return d if not off else out
        for j in d.get("content") or []:
            loc = j.get("location") or {}
            if not wanted(j.get("name") or "") or not loc.get("remote") or loc.get("hybrid"):
                continue
            f = get(f"https://api.smartrecruiters.com/v1/companies/{s}/postings/{j['id']}", tries=3)
            sec = ((f.get("jobAd") or {}).get("sections") or {}) if isinstance(f, dict) else {}
            out.append(row("smartrecruiters", s, (j.get("company") or {}).get("name"), j["name"], place("Remote", loc.get("fullLocation") or loc.get("city"), "country " + (loc.get("country") or "").upper()),
                           f"https://jobs.smartrecruiters.com/{s}/{j['id']}", j.get("releasedDate"), " ".join((x or {}).get("text") or "" for x in sec.values() if isinstance(x, dict)),
                           team=place_team((j.get("department") or {}).get("label"), (j.get("function") or {}).get("label"))))
        off += 100
        if off >= (d.get("totalFound") or 0):
            break
    return out


def workablefeed():
    """Every open job on Workable, one big file (they allow one download an hour)."""
    out, n, tmp = {}, 0, os.path.join(RAW, "workable-feed.xml.gz")
    if not os.path.exists(tmp) or time.time() - os.path.getmtime(tmp) > 20 * 3600:
        with urllib.request.urlopen(urllib.request.Request("https://www.workable.com/boards/workable.xml", headers=UA), timeout=300) as r, open(tmp + ".part", "wb") as f:
            while b := r.read(1 << 20):
                f.write(b)
        os.replace(tmp + ".part", tmp)
    op = gzip.open if open(tmp, "rb").read(2) == b"\x1f\x8b" else open
    root = None
    with op(tmp, "rb") as f:
        for ev, el in ET.iterparse(f, events=("start", "end")):
            if root is None:
                root = el
            if ev == "start" or el.tag != "job":
                continue
            n += 1
            j = {c.tag: (c.text or "").strip() for c in el}
            root.clear()
            if j.get("remote", "").lower() != "true" or not wanted(j.get("title", "")):
                continue
            where = place(j.get("city"), "country " + j["country"] if j.get("country") else "", "India" if j.get("country") == "IN" else "")
            if j["url"] in out:                          # one entry per country the job is open in
                out[j["url"]]["location"] += " / " + where
                continue
            try:
                day = email.utils.parsedate_to_datetime(j["date"]).strftime("%Y-%m-%d")
            except Exception:
                day = ""
            out[j["url"]] = row("workablefeed", j.get("company"), j.get("company"), j["title"], "Remote " + where, j["url"], day, j.get("description"))
    print(n, "jobs in the feed")
    return list(out.values())


def main(kind):
    t0 = time.time()
    p = os.path.join(RAW, f"boards-{kind}.jsonl")
    if kind == "workablefeed":
        rows = {r["url"]: r for r in workablefeed()}
        open(p, "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows.values())
        print(len(rows), f"remote jobs match, {time.time() - t0:.0f}s")
        return
    items = json.load(open(os.path.join(BASE, "data", kind + ".json"), encoding="utf-8"))
    key = lambda i: i["slug"] if isinstance(i, dict) else i
    donep = os.path.join(RAW, f"done-{kind}-{time.strftime('%Y-%m-%d')}.txt")
    done = set(open(donep, encoding="utf-8").read().split("\n")) if os.path.exists(donep) else set()
    rows, live, failed = {}, 0, 0
    if done and os.path.exists(p):
        rows = {x["url"]: x for x in map(json.loads, open(p, encoding="utf-8"))}
    items = [i for i in items if key(i) not in done]

    def safe(i):
        try:
            return globals()[kind](i)
        except Exception as e:
            return "failed"
    with ThreadPoolExecutor(WORKERS.get(kind, 8)) as ex, open(p, "a" if done else "w", encoding="utf-8") as save, open(donep, "a", encoding="utf-8") as donef:
        for n, (i, r) in enumerate(zip(items, ex.map(safe, items))):
            if r == "failed":
                failed += 1
                continue
            donef.write(key(i) + "\n")
            if r is None:
                continue
            live += 1
            fresh = {x["url"]: x for x in r if x["url"] not in rows}
            rows.update(fresh)
            save.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in fresh.values())
            if n % 200 == 0:
                save.flush(), donef.flush()
                print(kind, n, len(items), len(rows), "failed", failed, f"{time.time() - t0:.0f}s", flush=True)
    print(f"{kind}: {len(items)} checked, {live} live, {failed} failed, {len(rows)} jobs, {time.time() - t0:.0f}s")
    if items and not live and not rows:
        sys.exit(f"{kind}: no board answered")


if __name__ == "__main__":
    main(sys.argv[1])
