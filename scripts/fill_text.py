"""Fetch the full ad for jobs found without one (fund boards, Y Combinator), unless clearly tied to another place."""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
import search_ats as ats
from pull_company_boards import RAW
import judge
def fill(j):
    if j["text"] or judge.judge(j)[0] in ("elsewhere", "low pay"): return j
    try: d = ats.job_details(j["url"])
    except Exception: d = None
    if d:
        j["text"] = ats.config.plain_text(d["text"]); j["location"] = (d["location"].strip() or j["location"]) + " | " + j["location"]
        if d["remote"] is False: j["text"] = "This role is hybrid or on-site per its careers page. " + j["text"]
    else: j["dead"] = True
    return j
for name in sys.argv[1:]:
    p = os.path.join(RAW, f"boards-{name}.jsonl"); rows = [json.loads(l) for l in open(p, encoding="utf-8")]
    with ThreadPoolExecutor(12) as ex: rows = list(ex.map(fill, rows))
    open(p, "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)
    print(name, len(rows), "with text", sum(bool(r["text"]) for r in rows), "gone", sum(bool(r.get("dead")) for r in rows))
