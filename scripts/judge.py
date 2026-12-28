"""Put every job found into one list and sort by how open it is to you. Writes raw/judged.jsonl.
Groups: open (names your country/region or worldwide), unstated (remote, no place given),
elsewhere (tied to another place), office, junk pay. Nothing is thrown away: each row keeps its reason."""
import csv, glob, json, os, re, collections
import config
from pull_company_boards import BASE, RAW, wanted

csv.field_size_limit(10 ** 8)
FX = {"USD": 1, "$": 1, "EUR": 1.1, "€": 1.1, "GBP": 1.27, "£": 1.27, "CAD": .73, "AUD": .66, "CHF": 1.12, "SGD": .75, "INR": .012, "₹": .012}
OPEN_LOC = re.compile(r"\b(india|apac|asia|asia.pacific|worldwide|world|anywhere|global|globally|international|bangalore|bengaluru|mumbai|delhi|pune|hyderabad|gurgaon|gurugram|noida|chennai)\b", re.I)
INDIA = re.compile(r"\b(india|bangalore|bengaluru|mumbai|delhi|pune|hyderabad|gurgaon|gurugram|noida|chennai|apac|asia)\b", re.I)
OPEN_TXT = re.compile(r"anywhere in the world|from anywhere|work(ing)? anywhere|worldwide|any country|any time ?zone|globally distributed|global(ly)? remote|remote.{0,12}global|"
                      r"(team|people|employees|colleagues|we.re|we are)[^.]{0,60}(across|in|from|around) (over |more than |the )?(\d+\+? countries|world|globe)|\bindia\b|\bAPAC\b(?! and EMEA customers)|hire (people )?(from )?(anywhere|globally|worldwide)|location.agnostic", re.I)
HARD = re.compile(r"\d (or more )?days? (a|per|/|each) ?week (in|at|from) (the|our|an)?|commuting distance|(this|the) (role|position) is (a )?(hybrid|on-?site|in.office)|hybrid (role|position|work schedule)|"
                  r"in.office (role|position)|relocat(e|ion) (to|is) (the|our|required)", re.I)
_b = "|".join(sorted(config.BLOCKED + config.US_STATES, key=len, reverse=True))
LOCK = re.compile(r"(must|should|need to|required to|have to|currently) (be )?(currently )?(based|reside|live|located|residing|living|physically located|resident)( and working)? (with)?in (the |either |one of )*(" + _b + r")(?![a-z])"
                  r"|(authori[sz](ed|ation)|eligible|eligibility|right|permitted|legally able|permission) to (live and )?work (legally )?(with)?in (the |either )*(" + _b + r")(?![a-z])"
                  r"|work authori[sz]ation (in|for) (the )?(" + _b + r")(?![a-z])"
                  r"|remote[ ,(\-–:]+(with)?(in|from|across)? ?(the )?(anywhere in )?(the )?(" + _b + r")(?![a-z])(?!.{0,12}(time|hours))"
                  r"|(anywhere|candidates|applicants|based|located|hire|hiring) (with)?(in|from|across) (the |continental |contiguous )*(" + _b + r")(?![a-z])(?!.{0,12}(time|hours))"
                  r"|(?<![a-z])(" + _b + r")( residents| candidates| applicants)? only(?![a-z])|(?<![a-z])(us|u\.s\.|uk|eu|europe|canada)[- ]based (candidates|applicants|role|position|remote)", re.I)


def usd(pay):
    best = 0
    for cur, rate in FX.items():
        if cur in (pay or ""):
            for n, k in re.findall(r"(\d[\d,.]*)\s?([kK]?)", pay):
                try:
                    v = float(n.replace(",", "").rstrip(".")) * (1000 if k else 1)
                except ValueError:
                    continue
                if re.search("hour", pay, re.I) and v < 1000: v *= 2000
                elif re.search("month", pay, re.I) and v < 60000: v *= 12
                if v >= 5000: best = max(best, v * rate)
            break
    return round(best)


def load():
    for p in glob.glob(os.path.join(RAW, "boards-*.jsonl")):
        for l in open(p, encoding="utf-8"):
            yield json.loads(l)
    import time
    for p, src in (("himalayas-jobs.csv", "himalayas"), ("boards-jobs.csv", "")):
        p = os.path.join(RAW, p)
        if os.path.getmtime(p) < time.time() - 86400: continue
        for r in csv.DictReader(open(p, encoding="utf-8")):
            if not wanted(r["title"]): continue
            loc = r["locationRestrictions"]
            if src and not loc: loc = "Worldwide (Himalayas tag)"
            yield dict(source=src or r["query"], slug=r["companySlug"], company=r["companyName"], title=r["title"], location=loc, url=r["applicationLink"] or r["guid"],
                       posted=time.strftime("%Y-%m-%d", time.gmtime(int(float(r["pubDate"] or 0)))), text=r["description"],
                       pay=f"{r['currency']} {r['minSalary']}-{r['maxSalary']} {r['salaryPeriod']}" if r["maxSalary"] else "")


def judge(j):
    loc, txt = f"{j['location']} {j['title']}", j["text"]
    top = usd(j["pay"])
    if top and top < config.PAY_FLOOR_USD: return "low pay", str(top)
    bare = re.sub(r"\[country [^\]]*\]|\[[^\]]*\]|country \w\w\b", "", loc)
    hq = re.search(r"\[(.*?)\]", loc)
    m = HARD.search(txt)
    if m: return "office", m.group(0)
    ol = OPEN_LOC.search(re.sub(r"\[[^\]]*\]", "", j["location"]))  # the location field only: "Global" in a title says nothing
    lk = LOCK.search(txt)
    ot = OPEN_TXT.search(txt)
    if ol:
        if lk and not INDIA.search(bare): return "check", f"loc {ol.group(0)} but text: {lk.group(0)}"
        return "open", "location: " + ol.group(0)
    bl = config.BLOCKED_RE.search(bare) or config.US_STATE_RE.search(bare) or config.US_STATE_CODE_RE.search(bare) or re.search(r"\bcountry (US|CA|GB|DE|FR|ES|BR|AU|NL|IE|IL)\b", loc)
    if bl:
        if ot and not lk and re.search("remote", bare, re.I): return "check", f"loc {bl.group(0)} but text: {ot.group(0)}"
        return "elsewhere", bl.group(0)
    if lk and not (ot and INDIA.search(ot.group(0))): return "elsewhere", "text: " + lk.group(0)
    if not config.US_OPEN and re.search(r"401\s?\(?k\)?", txt, re.I) and not ot: return "elsewhere", "401k"
    if ot: return "open", "text: " + ot.group(0)
    return "unstated", bare[:60]


if __name__ == "__main__":
    seen, rows = {}, []
    for j in load():
        k = (re.sub(r"[^a-z0-9]", "", j["company"].lower()), re.sub(r"[^a-z0-9]", "", j["title"].lower()))
        if k in seen:
            o = seen[k]                     # same job elsewhere: keep the copy with the fullest text
            if len(j["text"]) > len(o["text"]): o.update({**j, "location": j["location"]})
            continue
        seen[k] = j; rows.append(j)
    for j in rows:
        j["group"], j["why"] = judge(j)
        # individual-contributor support roles are below the seniority wanted
        if re.search(r"customer (success|experience|onboarding|marketing) manager|onboarding manager|community (manager|moderator)", j["title"], re.I) \
                and not re.search(r"senior|sr\.?\b|head|lead|director|principal|founding|vp|product", j["title"], re.I) and j["group"] in ("open", "check", "unstated"):
            j["group"], j["why"] = "below level", j["title"]
    with open(os.path.join(RAW, "judged.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(len(rows), collections.Counter(r["group"] for r in rows).most_common())
    print(collections.Counter((r["source"], r["group"]) for r in rows if r["group"] in ("open", "check", "unstated")).most_common(40))
