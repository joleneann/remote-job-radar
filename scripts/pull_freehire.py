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

API = "https://freehire.me/api/v1/jobs/search?"
UA = {"User-Agent": "remote-job-radar/1.0"}
STAMP = os.path.join(RAW, "last-freehire-run.txt")
LAST, TURN, failed, short = [0.0], threading.Lock(), [], []


def get(**q):
    for n in range(4):
        with TURN:                                            # their limit for paging is 2 requests a second
            time.sleep(max(0, LAST[0] + 0.55 - time.time()))
            LAST[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(min(60, int(e.headers.get("Retry-After") or 5 * (n + 1))))
        except Exception:
            time.sleep(3 * (n + 1))
    failed.append(str(q)[:120])
    return {"data": [], "meta": {}}


def pages(name, **q):
    """Read every page. The site stops at 10,000 ads a search, so a bigger one is read from both ends."""
    ask = lambda a: get(limit=100, offset=a[1], sort="created_at", order=a[0], **q)
    d = ask(("desc", 0))
    total, out = d["meta"].get("total") or 0, list(d["data"])
    todo = [("desc", o) for o in range(100, min(total, 10000), 100)] + [("asc", o) for o in range(0, min(max(total - 10000, 0), 10000), 100)]
    with ThreadPoolExecutor(6) as ex:
        for x in ex.map(ask, todo):
            out += x["data"]
    if total > 20000:
        short.append(f"{name}: {total - 20000} of {total} out of reach")
    print(f"{name}: {len(out)} of {total}", flush=True)
    return out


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
        new = dict(posted_within_days=max(rules.DAILY_HOURS // 24, math.ceil(gap / 24) + 1 if gap > rules.DAILY_HOURS else 0))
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
