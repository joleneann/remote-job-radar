"""Look everywhere at once, free: job sites, every company board in data/, Workable, Hacker News, fund
portfolios and Y Combinator. No search credits used. Takes about 25 minutes, most of it Greenhouse's speed limit.
Writes raw/judged.jsonl (every role with its group) and new-roles-<date>.csv (roles worth reading that
no earlier sweep showed you).

Run: python scripts/full_sweep.py full     every open job, every source (do this once)
     python scripts/full_sweep.py          daily: last 48 hours on freehire, plus the job sites; employers' own pages on Mondays
Then read each ad before trusting its group: python scripts/check_form.py "company~title"
"""
import csv, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

import rules

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
SEEN = os.path.join(BASE, "seen-roles.txt")
os.makedirs(RAW, exist_ok=True)


def run(*cmd):
    t = time.time()
    log = open(os.path.join(RAW, f"log-{'-'.join(cmd).replace('.py', '')}.txt"), "w", encoding="utf-8")
    code = subprocess.run([sys.executable, os.path.join(BASE, "scripts", cmd[0]), *cmd[1:]], stdout=log, stderr=log,
                          env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode
    print(f"{' '.join(cmd)}: {'done' if code == 0 else 'FAILED, see ' + log.name} ({time.time() - t:.0f}s)", flush=True)
    return code


# fund boards first: they add new companies to the list the board scans read
failed = run("pull_fund_boards.py")
full = "full" in sys.argv
# employers' own pages are read once a week; the other sources every day
pages = full or time.localtime().tm_wday == rules.EMPLOYER_PAGES_DAY
jobs = [("pull_freehire.py", "full" if full else "daily"), ("pull_himalayas.py",), ("pull_boards.py",), ("pull_yc.py",), ("pull_company_boards.py", "workable"),
        ("pull_company_boards.py", "hn")] + \
       ([("pull_company_boards.py", k) for k in ("greenhouse", "lever", "ashby")] if pages else []) + \
       ([("pull_more_ats.py", k) for k in ("bamboohr", "join", "recruitee", "teamtailor", "breezy", "personio", "pinpoint", "smartrecruiters")] if pages else []) + \
       [("pull_more_sites.py", k) for k in ("dynamite", "wellfound", "dailyremote", "cryptojobslist", "peopleperhour", "braintrust", "guru",
                                            "freelancer", "exitfive", "workatastartup", "builtin", "wwrcontract", "feeds")]
with ThreadPoolExecutor(len(jobs)) as ex:          # each reads a different website
    failed += sum(ex.map(lambda j: run(*j), jobs))
failed += run("fill_text.py", "funds", "yc")
if run("judge.py"):
    sys.exit("sorting failed, nothing written")

seen = set(open(SEEN, encoding="utf-8").read().split("\n")) if os.path.exists(SEEN) else set()
rows = [r for r in map(json.loads, open(os.path.join(RAW, "judged.jsonl"), encoding="utf-8"))
        if full or r["url"] not in seen]          # every group: a script's guess about place never hides an ad
old = [r for r in rows if rules.too_old(r.get("posted"))]
if old:
    json.dump([[r["company"], r["title"], r["posted"], r["url"]] for r in old], open(os.path.join(RAW, "too-old.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    rows = [r for r in rows if not rules.too_old(r.get("posted"))]
print(f"{len(old)} jobs posted more than {rules.MAX_AGE_DAYS} days ago left out (raw/too-old.json)")
# jobs that state pay under the floor are out; an ad that mentions contract or part-time work is kept to be read, unless its hourly rate is under
full_time = lambda r: not r.get("contract") and not rules.NOT_FULL_TIME.search(f"{r['title']} {r.get('text') or ''}")
low = [r for r in rows if rules.below_floor(r.get("pay")) and (full_time(r) or re.search(r"(per|an|a|/) ?(hour|hr)\b", r["pay"], re.I))]
if low:
    json.dump([[r["company"], r["title"], r["pay"], r["url"]] for r in low], open(os.path.join(RAW, "below-pay-floor.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    gone = {r["url"] for r in low}
    rows = [r for r in rows if r["url"] not in gone]
print(f"{len(low)} jobs below the pay floor left out (raw/below-pay-floor.json)")
out = os.path.join(BASE, f"new-roles-{time.strftime('%Y-%m-%d')}.csv")
if rows:
    keys = ["contract", "group", "company", "team", "title", "location", "pay", "posted", "source", "url"]
    with open(out, "a" if os.path.exists(out) else "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        if f.tell() == 0:
            w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (not rules.open_place(r.get("location")), rules.turn(r.get("team"), r["title"]), not r.get("contract"), r["group"] != "open", r["company"].lower())))
    open(SEEN, "a", encoding="utf-8").write("".join(r["url"] + "\n" for r in rows))
print(f"{len(rows)} new roles to read" + (f" -> {out}" if rows else "") + (f"; {failed} step(s) failed" if failed else ""))
