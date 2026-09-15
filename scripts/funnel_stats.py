"""Stage-by-stage funnel counts for one run, from raw/ and apply-queue.csv.

Careers-page (ATS) jobs are re-checked against their live job data (0 Serper credits),
with every check run independently so multi-check failures are visible. Each drop is
then attributed to the FIRST check it fails, in this fixed order:
  1 structured remote field  2 location  3 job text  4 title  5 no remote signal
so the attributed counts add up to the total.
"""
import csv
import glob
import json
import os
import re
import sys
import time
from collections import Counter

csv.field_size_limit(10 ** 7)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "raw")
sys.path.insert(0, os.path.join(BASE, "scripts"))
import search_ats as ats  # noqa: E402

ns = {"__file__": os.path.join(BASE, "scripts", "companies_from_jobs.py")}
src = open(ns["__file__"], encoding="utf-8").read()
exec(src.split("companies = defaultdict")[0], ns)  # title rules only, no file writes


def pct(n, d):
    return f"{n} ({100 * n / d:.1f}%)" if d else f"{n}"


def line(label, n, d=None):
    print(f"  {label:58} {pct(n, d) if d else n}")


run = sorted(glob.glob(os.path.join(RAW, "serper-*.json")))[-1]
run_date = os.path.basename(run)[7:17]
print(f"FUNNEL, run of {run_date}\n")

# ------------------------------------------------------------------ 1. raw volume
print("1. RAW VOLUME (listings pulled, before any filtering)")
board_raw = Counter()
board_raw["realworkfromanywhere"] = sum(open(f, encoding="utf-8").read().count("<item>") for f in glob.glob(os.path.join(RAW, "rwfa-*.xml")))
for f in glob.glob(os.path.join(RAW, "wwr-*.xml")):
    board_raw["weworkremotely"] += open(f, encoding="utf-8").read().count("<item>")
for f in glob.glob(os.path.join(RAW, "jobicy-*.json")):
    board_raw["jobicy"] += len(json.load(open(f, encoding="utf-8")).get("jobs", []))
board_raw["remoteok"] = sum(len(json.load(open(f, encoding="utf-8"))) - 1 for f in glob.glob(os.path.join(RAW, "remoteok-*.json")))
board_raw["workingnomads"] = len(json.load(open(os.path.join(RAW, "workingnomads.json"), encoding="utf-8")))
d4 = json.load(open(os.path.join(RAW, "4dayweek.json"), encoding="utf-8"))
board_raw["4dayweek"] = len(d4.get("data", d4.get("jobs", [])))
board_raw["remotive"] = len(json.load(open(os.path.join(RAW, "remotive.json"), encoding="utf-8")).get("jobs", []))
hima = list(csv.DictReader(open(os.path.join(RAW, "himalayas-jobs.csv"), encoding="utf-8")))
serp = json.load(open(run, encoding="utf-8"))
total_boards = sum(board_raw.values())
grand = len(hima) + total_boards + len(serp)
line("Himalayas API (title, India and seniority filters)", len(hima))
for k, v in board_raw.most_common():
    line(f"board feed: {k}", v)
line("board feeds, total", total_boards)
line("careers-page (ATS) search results via Google", len(serp))
line("ALL SOURCES", grand)

# ------------------------------------------------------------------ 2. board feeds
print("\n2. BOARD FEEDS")
boards = list(csv.DictReader(open(os.path.join(RAW, "boards-jobs.csv"), encoding="utf-8")))
line("raw listings", total_boards)
line("open to India/APAC/worldwide by board label (after dedupe)", len(boards))
line("dropped: label locks to another region, or duplicate", total_boards - len(boards), total_boards)

# ------------------------------------------------------------------ 3. ATS checks
print("\n3. CAREERS-PAGE (ATS) SEARCH, every result re-checked live")
links, dupes = [], 0
seen_links = set()
for r in serp:
    link = r["link"].split("?")[0].rstrip("/")
    if link in seen_links:
        dupes += 1
        continue
    seen_links.add(link)
    links.append((link, r["title"]))

rows = []
for link, search_title in links:
    d = ats.job_details(link)
    time.sleep(0.4)
    if not d:
        rows.append({"link": link, "fails": ["unreachable"], "remote_tag": False, "us_hours": False})
        continue
    title = d["title"] or search_title
    place = f'{d["location"]} {title}'
    fails = []
    if d["remote"] is False:
        fails.append("1 remote field")
    if ats.LOCKED_PLACE.search(place) and not ats.OK_PLACE.search(place):
        fails.append("2 location")
    if ats.NOT_REMOTE_TEXT.search(d["text"]):
        fails.append("3 job text")
    if ats.config.title_dropped(title):
        fails.append("4 title")
    if not fails and d["remote"] is None and not re.search(r"\bremote\b", f'{place} {d["text"][:3000]}', re.I):
        fails.append("5 no remote signal")
    rows.append({"link": link, "fails": fails, "remote_tag": d["remote"] is True,
                 "us_hours": bool(ats.US_HOURS.search(d["text"]))})

n = len(serp)
line("search results", n)
line("dropped: duplicate link in results", dupes, n)
line("unique jobs checked", len(rows))
attributed = Counter(r["fails"][0] for r in rows if r["fails"])
for stage in ["1 remote field", "2 location", "3 job text", "4 title", "5 no remote signal", "unreachable"]:
    line(f"dropped at {stage}", attributed.get(stage, 0), n)
kept = [r for r in rows if not r["fails"]]
line("kept after ATS checks", len(kept), n)
line("kept but flagged: US hours mentioned", sum(r["us_hours"] for r in kept), n)
multi = sum(len([f for f in r["fails"] if f[0] in "1234"]) > 1 for r in rows)
line("drops that failed more than one check (counted once, first stage)", multi)
print("  every check failed, not attributed (a job can appear in several):")
for stage, c in sorted(Counter(f for r in rows for f in r["fails"]).items()):
    print(f"    {stage:56} {c}")

# ------------------------------------------------------------------ 4. the sharp one
print("\n4. TAGGED REMOTE BUT NOT")
tagged = [r for r in rows if r["remote_tag"]]
failed = [r for r in tagged if any(f[0] in "123" for f in r["fails"])]
line("ATS jobs whose own data marks them remote", len(tagged))
line("of those, failed location or job-text check", len(failed), len(tagged))
line("all ATS results returned for a 'remote' search", len(rows))
failed_any = [r for r in rows if any(f[0] in "123" for f in r["fails"])]
line("of those, failed remote field, location or job text", len(failed_any), len(rows))

# ------------------------------------------------------------------ 5. merge into queue
print("\n5. MERGE, TITLE RULES, APPLY QUEUE")
merged = hima + boards + list(csv.DictReader(open(os.path.join(RAW, "ats-jobs.csv"), encoding="utf-8")))
line("jobs entering merge (Himalayas + boards + ATS kept)", len(merged))
keys, dup2, place2, title2, ok2 = set(), 0, 0, 0, 0
for r in merged:
    k = (re.sub(r"[^a-z0-9]", "", r["companyName"].lower()), r["title"].strip().lower())
    if k in keys:
        dup2 += 1
        continue
    keys.add(k)
    if ns["place_locked"](r["title"]):
        place2 += 1
    elif not ns["suits"](r["title"]):
        title2 += 1
    else:
        ok2 += 1
m = len(merged)
line("dropped: duplicate across sources", dup2, m)
line("dropped: title names a locked region", place2, m)
line("dropped: title outside target roles (sales, product, junior)", title2, m)
queue = list(csv.DictReader(open(os.path.join(BASE, "apply-queue.csv"), encoding="utf-8")))
line("APPLY QUEUE", len(queue), grand)
for k, v in Counter(q["source"].split(":")[0] for q in queue).most_common():
    print(f"    {k:56} {v}")

# ------------------------------------------------------------------ 6. cost
print("\n6. COST AND RUNS")
runs = sorted(glob.glob(os.path.join(RAW, "serper-*.json")))
news = sorted(glob.glob(os.path.join(BASE, "new-jobs-*.csv")))
line("search runs so far", len(runs))
line("weekly refresh runs so far (new-jobs files)", len(news))
for f in news:
    print(f"    {os.path.basename(f):56} {sum(1 for _ in open(f, encoding='utf-8')) - 1} new")
