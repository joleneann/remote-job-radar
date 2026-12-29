"""Read freehire.me's free public job API: ads copied from 424 places, including Ashby and LinkedIn. No key needed.

Nothing is dropped for place, pay, level or age. Place and pay are only noted, and the ad is read before anyone decides.

Usage: python scripts/pull_freehire.py full        every open ad
       python scripts/pull_freehire.py daily       last 48 hours, or since the last run if a day was missed
Writes raw/boards-freehire.jsonl
"""
import json, math, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

import rules
from pull_company_boards import RAW, row

API = "https://freehire.me/api/v1/"
UA = {"User-Agent": "remote-job-radar/1.0"}
STAMP = os.path.join(RAW, "last-freehire-run.txt")
LAST, TURN, failed, short = [0.0], threading.Lock(), [], []


def get(where="agent/jobs/search", **q):                     # the ordinary search cuts every ad at 1,000 characters; this one gives it whole
    for n in range(4):
        with TURN:                                            # their limits: 2 requests a second with an offset, 5 without
            time.sleep(max(0, LAST[0] + (0.55 if "offset" in q else 0.25) - time.time()))
            LAST[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(API + where + "?" + urllib.parse.urlencode(q), headers=UA), timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(min(60, int(e.headers.get("Retry-After") or 5 * (n + 1))))
        except Exception:
            time.sleep(3 * (n + 1))
    failed.append(str(q)[:120])
    return {"data": [], "meta": {}}


def counts(facet, **q):
    """How many ads each value of a filter holds, for example each source."""
    d = get("jobs/facets", **q).get("data") or {}
    return (d.get("facets") or {}).get(facet) or {} if isinstance(d, dict) else {}


def read(want, **q):
    """Every ad in one search, counted once. The site's pages are not in a fixed order: some ads come up twice and others never, so
    a search of more than one page is read again in another order until a reading brings almost nothing new."""
    got = {}
    for sort, order in (("created_at", "desc"), ("created_at", "asc"), ("posted_at", "desc"), ("posted_at", "asc")):
        before = len(got)
        ask = lambda o: get(limit=100, sort=sort, order=order, description_format="text", **({"offset": o} if o else {}), **q)
        with ThreadPoolExecutor(4) as ex:
            for d in ex.map(ask, range(0, min(want, 10000), 100)):
                got.update((j["public_slug"], j) for j in d["data"])
        if want <= 100 or len(got) >= want or (before and len(got) - before <= max(1, want * 0.005)):
            break
    return got


def slices(total, q, by=("source", "seniority", "is_tech")):
    """Cut a search into parts small enough to read whole: small values of a filter share a part, big ones are cut again by the next filter."""
    if total <= 100 or not by:
        return [(total, q)]
    values, out, pack, size = counts(by[0], **q), [], [], 0
    for v, n in sorted(values.items(), key=lambda x: x[1]):
        if n > 100:
            out += slices(n, {**q, by[0]: v}, by[1:])
            continue
        if pack and size + n > 100:
            out.append((size, {**q, by[0]: ",".join(pack)}))
            pack, size = [], 0
        pack.append(v)
        size += n
    if pack:
        out.append((size, {**q, by[0]: ",".join(pack)}))
    rest = total - sum(values.values())                      # ads that carry no value for this filter
    if rest > 0:
        out += slices(rest, {**q, by[0] + "_exclude": ",".join(values)} if values else q, by[1:])
    return out


def pages(name, **q):
    """One search, read in small parts, with a count of the different ads found."""
    total, got = get(limit=1, **q)["meta"].get("total") or 0, {}
    with ThreadPoolExecutor(6) as ex:
        for x in ex.map(lambda part: read(part[0], **part[1]), slices(total, q) if total else []):
            got.update(x)
    lost = total - len(got)
    if lost > max(5, total * 0.01):
        short.append(f"{name}: {lost} of {total} not found")
    print(f"{name}: {len(got)} different ads of {total}", flush=True)
    return list(got.values())


def pay(e):
    lo, hi = e.get("salary_min"), e.get("salary_max")
    return f"{e.get('salary_currency') or ''} {lo or hi}-{hi or lo} per {e.get('salary_period') or '?'}".strip() if lo or hi else ""


def searches(new):
    for f in rules.FIELDS:
        yield f + ", remote", dict(category=f, work_mode="remote", **new)
        # many remote ads carry no remote tag, so ads with no tag are read too when they name India or no place
        for tag in (dict(countries="IN"), dict(regions="none"), dict(regions="global")):
            yield f"{f}, no office tag, {list(tag.values())[0]}", dict(category=f, work_mode_exclude="onsite,hybrid,remote", **tag, **new)
    yield "open worldwide, any field", dict(regions="global", **new)
    for p in rules.PHRASES:
        yield f'"{p}" in the title, remote, any field', dict(q=f'title:"{p}"', work_mode="remote", **new)


def main(mode):
    new = {}
    if mode == "daily":
        last = float(open(STAMP).read()) if os.path.exists(STAMP) else 0
        gap = (time.time() - last) / 3600 if last else 0
        new = dict(open_within_days=      # first seen by the site in this window; its other date filter skips ads that state no date
                   max(rules.DAILY_HOURS // 24, math.ceil(gap / 24) + 1 if gap > rules.DAILY_HOURS else 0))
    began, rows, other = time.time(), {}, {}
    for name, q in searches(new):
        for j in pages(name, **q):
            if j["public_slug"] in rows: continue
            if rules.plainly_other_work(j["title"]):
                other[j["title"]] = other.get(j["title"], 0) + 1
                continue
            e = j.get("enrichment") or {}
            r = row("freehire", j.get("source") or "", j.get("company"), j["title"], j.get("location") or "", "https://freehire.me/jobs/" + j["public_slug"],
                    j.get("posted_at") or j.get("created_at"), j.get("description") or "", pay(e))
            r["contract"] = (e.get("employment_type") or j.get("employment_type")) in ("contract", "part_time", "freelance") or None
            r["apply"], r["work_mode"], r["countries"] = j.get("apply_url"), j.get("work_mode"), j.get("countries")
            rows[j["public_slug"]] = r
    if not rows:
        sys.exit("freehire: nothing read")
    open(os.path.join(RAW, "boards-freehire.jsonl"), "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows.values())
    json.dump(other, open(os.path.join(RAW, "rejected-pull_freehire.json"), "w", encoding="utf-8"), ensure_ascii=False)
    if not failed:
        open(STAMP, "w").write(str(began))
    print(f"freehire {mode} {new or ''}: {len(rows)} ads to read, {sum(other.values())} plainly other work, {len(failed)} requests failed {failed[:3]}, {short or 'nothing out of reach'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "daily")
