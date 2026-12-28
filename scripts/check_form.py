"""Print the location, pay and experience lines of an ad, plus any work-permit question on its Greenhouse form.
The form often gives away a country limit the ad never mentions.
Usage: python scripts/check_form.py "company~title" ..."""
import json, os, re, sys
from pull_company_boards import RAW, get
P = r"[Rr]emote|authori[sz]ed|eligible|based in|located|reside|time ?zone|[Oo]verlap|hybrid|anywhere|globally|\d\+? years|salary|[$€£]\d"
rows = [json.loads(l) for l in open(os.path.join(RAW, "judged.jsonl"), encoding="utf-8")]
for a in sys.argv[1:]:
    c, t = a.lower().split("~")
    for r in rows:
        if c in r["company"].lower() and t in r["title"].lower() and r["group"] in ("open", "check", "unstated"):
            x, out, last = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r["text"] or "")), [], -999
            for m in re.finditer(P, x):
                if m.start() - last > 170:
                    last = m.start()
                    out.append(x[max(0, last - 80):last + 150])
            print(f"\n## {r['company']} | {r['title']} | {r['location'][:80]} | {r['pay']} | {r['posted']} | {r['url']}\n", " ~ ".join(out[:9]))
            m = re.search(r"greenhouse", r["source"]) and re.search(r"(\d{6,})", r["url"])
            d = m and get(f"https://boards-api.greenhouse.io/v1/boards/{r['slug']}/jobs/{m[1]}?questions=true")
            if isinstance(d, dict):
                print("  FORM:", [q["label"][:130] for q in d.get("questions", []) if re.search(r"authori|sponsor|visa|locat|countr|resid|eligib|time ?zone|state", q["label"], re.I)])
            break
