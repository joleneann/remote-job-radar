"""Look everywhere at once, free: job sites, every company board in data/, Workable, Hacker News, fund
portfolios and Y Combinator. No search credits used. Takes about 25 minutes, most of it Greenhouse's speed limit.
Writes raw/judged.jsonl (every role with its group) and new-roles-<date>.csv (roles worth reading that
no earlier sweep showed you).

Run: python scripts/full_sweep.py
Then read each ad before trusting its group: python scripts/check_form.py "company~title"
"""
import csv, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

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
jobs = [("pull_himalayas.py",), ("pull_boards.py",), ("pull_yc.py",)] + \
       [("pull_company_boards.py", k) for k in ("greenhouse", "lever", "ashby", "workable", "hn")]
with ThreadPoolExecutor(len(jobs)) as ex:          # each reads a different website
    failed += sum(ex.map(lambda j: run(*j), jobs))
failed += run("fill_text.py", "funds", "yc")
if run("judge.py"):
    sys.exit("sorting failed, nothing written")

seen = set(open(SEEN, encoding="utf-8").read().split("\n")) if os.path.exists(SEEN) else set()
rows = [r for r in map(json.loads, open(os.path.join(RAW, "judged.jsonl"), encoding="utf-8"))
        if r["group"] in ("open", "check", "unstated") and r["url"] not in seen]
out = os.path.join(BASE, f"new-roles-{time.strftime('%Y-%m-%d')}.csv")
if rows:
    keys = ["group", "company", "title", "location", "pay", "posted", "source", "url"]
    with open(out, "a" if os.path.exists(out) else "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        if f.tell() == 0:
            w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["group"] != "open", r["company"].lower())))
    open(SEEN, "a", encoding="utf-8").write("".join(r["url"] + "\n" for r in rows))
print(f"{len(rows)} new roles to read" + (f" -> {out}" if rows else "") + (f"; {failed} step(s) failed" if failed else ""))
