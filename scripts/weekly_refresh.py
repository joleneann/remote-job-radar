"""Weekly job refresh. Re-pulls Himalayas and the board feeds, rebuilds the apply
queue, and writes new-jobs-<date>.csv holding only jobs not seen in any earlier
run, so Jolene reviews just what's new.

Run: py scripts/weekly_refresh.py   (from hiring-managers/)
"""
import csv
import os
import subprocess
import sys
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEN = os.path.join(BASE, "seen-jobs.txt")
QUEUE = os.path.join(BASE, "apply-queue.csv")

seen = set(open(SEEN, encoding="utf-8").read().split()) if os.path.exists(SEEN) else set()
if not seen and os.path.exists(QUEUE):
    # first run: everything already in the queue counts as seen
    seen = {r["apply_url"] for r in csv.DictReader(open(QUEUE, encoding="utf-8"))}

env = dict(os.environ, PYTHONIOENCODING="utf-8")
for script in ["pull_himalayas.py", "pull_boards.py", "search_ats.py", "companies_from_jobs.py"]:
    print(f"running {script}", flush=True)
    subprocess.run([sys.executable, os.path.join(BASE, "scripts", script)], check=True, env=env,
                   stdout=subprocess.DEVNULL)

queue = list(csv.DictReader(open(QUEUE, encoding="utf-8")))
new = [r for r in queue if r["apply_url"] not in seen]
out = os.path.join(BASE, f"new-jobs-{date.today().isoformat()}.csv")
if new:
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(new[0]))
        w.writeheader()
        w.writerows(new)
open(SEEN, "w", encoding="utf-8").write("\n".join(sorted(seen | {r["apply_url"] for r in queue})))
print(f"{len(queue)} jobs in queue, {len(new)} new" + (f" -> {out}" if new else ""))
