"""The job search rules, settled 29 December 2026. This file is what the scripts obey; change a rule here and nowhere else.

A script may turn away three things only: a title that is plainly another profession (OTHER_WORK), an ad that is already
MAX_AGE_DAYS old or more on the day it would be added, and a job whose
stated pay is below the floor (FLOOR_INR) at full-time hours. Place, level and working hours never drop an ad, and an ad that states no pay
is kept. Everything else is read in full before it is kept or left off.
"""
import datetime, re

DAILY_HOURS = 48                    # a daily run reads ads posted in the last 48 hours, or since the last run if that was longer ago
LINKEDIN_POSTS = ["GTM Engineer", "Growth Product", "Head of Growth", "Head of Marketing", "Product Marketing"]     # weekly, "hiring" + each
EMPLOYER_PAGES_DAY = 0              # Monday: employers' own job pages (about 50,000 companies) are a weekly backup, not a daily read
LINKEDIN_POSTS_EACH, LINKEDIN_MAX_USD = 100, 1.00
NEVER_USE = ["sumble", "upwork", "flexjobs", "contra.com"]

# whole fields read on freehire, plus phrases looked for in every field, because a GTM engineer may be filed under engineering
FIELDS = ["marketing", "product", "customer_success", "operations", "business_analysis", "creative"]
PHRASES = ["gtm", "go-to-market", "growth", "growth engineer", "lifecycle", "retention", "referral", "funnel", "expansion", "activation", "onboarding",
           "revenue operations", "revops", "product marketing", "partnerships", "community", "creator", "consumer insights", "user research",
           "pricing", "chief of staff", "founder's office", "general manager", "head of", "fractional", "founding", "health coach", "nutrition"]

# plainly another profession. A title that also names one of the kinds of work in MY_WORK is always kept.
OTHER_WORK = re.compile(
    r"\b(nurse|nursing|physician|surgeon|dentist|dental|pharmacist|therapist|psychiatrist|psychologist|radiolog\w+|caregiver|veterinarian|paramedic|phlebotom\w+|"
    r"driver|courier|warehouse|forklift|mechanic|electrician|plumber|welder|carpenter|machinist|technician|janitor|cleaner|housekeep\w+|security guard|cook|chef|"
    r"barista|waiter|bartender|cashier|teacher|tutor|professor|lecturer|accountant|accounting|bookkeep\w+|auditor|payroll|actuar\w+|underwriter|tax|"
    r"attorney|lawyer|paralegal|counsel|(back.?end|front.?end|full.?stack|software|devops|cloud|network|security|data|machine learning|ml|ai|qa|test|firmware|embedded|"
    r"hardware|mechanical|electrical|civil|structural|chemical|site reliability|platform|systems?|ios|android|mobile|java|python|php|\.net|react|node|salesforce) "
    r"(engineer|developer|architect|programmer|administrator)|programmer|database administrator|data scientist|scientist|translator|interpreter|call center|"
    r"intern|internship|werkstudent|working student|apprentice|trainee|claims adjuster|medical coder|loan officer|insurance agent)s?\b", re.I)
MY_WORK = re.compile(r"\bgtm\b|go.to.market|growth|market(ing|er)|lifecycle|retention|referral|funnel|expansion|activation|revops|revenue op|partnership|community|creator|"
                     r"consumer insight|user research|fractional|head of|chief|founding|product (manager|lead|owner)|customer success|nutrition|health coach", re.I)
BEGINNER = re.compile(r"\b(intern|internship|werkstudent|working student|apprentice|trainee)s?\b", re.I)


SAYS_REMOTE = re.compile(r"\bremote|work from home|\bwfh\b|work(ing)? from anywhere|distributed team|location.independent", re.I)


def plainly_other_work(title):
    """True only for another profession or a beginner post. When unsure it answers False, so the ad is read."""
    if BEGINNER.search(title or ""):
        return True
    return bool(OTHER_WORK.search(title or "")) and not MY_WORK.search(title or "")


# Employers file each job under a department. These are read first, in this order, but no department is ever left out:
# Rwazi keeps its GTM engineering job under Monetization, and Atticus its head of growth product under Product.
FIRST = [re.compile(p, re.I) for p in (r"\bgrowth\b", r"market(ing)?\b|\bgtm\b|go.to.market|brand|content|community|communications|creative",
                                       r"product\b|partnership|customer success|\bsuccess\b|customer experience|revenue|monetization|commercial|business operations|strategy")]


def turn(department, title=""):
    """0 is read first. Growth departments, then marketing, then product and customer teams, then everything else."""
    for text in (department or "", title or ""):
        for n, p in enumerate(FIRST):
            if p.search(text):
                return n
    return len(FIRST)

# Every way an ad's location label can say India: the country, the states and the smaller cities too. "Jaipur" alone is India.
INDIA_PLACES = (r"\bindia\b|bengaluru|bangalore|mumbai|\bdelhi\b|\bpune\b|hyderabad|gurugram|gurgaon|noida|chennai|kolkata|ahmedabad|jaipur|\bthane\b|lucknow|indore|bhopal|"
                r"nagpur|nashik|\bsurat\b|vadodara|rajkot|gandhinagar|kochi\b|cochin|kozhikode|thiruvananthapuram|trivandrum|coimbatore|madurai|mysore|mysuru|mangalore|visakhapatnam|"
                r"vijayawada|bhubaneswar|\bpatna\b|ranchi|raipur|guwahati|chandigarh|mohali|panchkula|ludhiana|amritsar|faridabad|ghaziabad|kanpur|varanasi|dehradun|udaipur|jodhpur|"
                r"secunderabad|puducherry|\bgoa\b|maharashtra|karnataka|tamil nadu|telangana|andhra pradesh|kerala\b|gujarat|rajasthan|haryana|uttar pradesh|madhya pradesh|west bengal|"
                r"odisha|\bbihar\b|jharkhand|chhattisgarh|uttarakhand|himachal|\bassam\b")

# The Location label on the ad ("Remote (Global)", "Worldwide", "Anywhere", "India (Remote)", "Remote - APAC").
# Every job system has a location field; ads with one of these labels are read first. Never used to drop a job.
OPEN_PLACE = re.compile(r"\bglobal|world ?-?wide|anywhere|everywhere|any location|international|country IN\b|\bapac\b|\basia\b|" + INDIA_PLACES, re.I)
ONE_COUNTRY = re.compile(r"anywhere,? (?:in )?(?:the )?(?:us\b|usa|u\.s|united|canada|qu[eé]bec|france|belgium|europe|emea|latam|latin|uk\b|nigeria|south in)|anywhere - (?:us|remote us)|anywhere \((?:us|usa|open)", re.I)


def open_place(location):
    """True when the ad's own location label is worldwide, India or Asia-Pacific."""
    return bool(OPEN_PLACE.search(location or "")) and not ONE_COUNTRY.search(location or "")



# Hard rule, 29 December 2026: any job, full-time, part-time, contract or fractional, that states pay below 20 lakh rupees a year at
# full-time hours, or the same in another currency, is out. A range is judged by its top figure. Ads that state no pay are kept.
FLOOR_INR = 2_000_000
IN_RUPEES = {"INR": 1, "USD": 93.5, "EUR": 99.7, "GBP": 119.3}       # rates of 29 December 2026
NOT_FULL_TIME = re.compile(r"part.?time|contract|freelance|fractional|project|hours (a|per) week|hourly", re.I)
CURRENCY = [("INR", r"₹|\bINR\b|\bRs\b|lakh|\bLPA\b"), ("GBP", r"£|\bGBP\b"), ("EUR", r"€|\bEUR\b"), ("USD", r"(?<![A-Z])\$|\bUSD\b|US\$")]
A_YEAR = [(2080, r"(per|an|a|/) ?(hour|hr)\b"), (52, r"(per|a|/) ?week"), (12, r"(per|a|/) ?(month|mo)\b|monthly"), (1, r"(per|a|/) ?(year|yr|annum)\b|annual|yearly|\bLPA\b|lakh")]


def rupees_a_year(pay):
    """The top of the stated pay in rupees a year, or None when the figure, currency or period is not stated."""
    pay = pay or ""
    money = next((c for c, p in CURRENCY if re.search(p, pay, re.I)), None)
    times = next((n for n, p in A_YEAR if re.search(p, pay, re.I)), None)
    figures = re.match(r"\D*(\d[\d,]*(?:\.\d+)?)\s*(k\b)?(?:[^\d+]{0,12}?(?:to|-|–|—)[^\d+]{0,6}(\d[\d,]*(?:\.\d+)?)\s*(k\b)?)?", pay, re.I)
    if not (money and times and figures):
        return None
    low, low_k, high, high_k = figures.groups()
    top = max(float(n.replace(",", "")) * (1000 if k else 1) for n, k in ((low, low_k or (high and high_k)), (high, high_k)) if n)
    if re.search(r"lakh|\bLPA\b", pay, re.I) and top < 1000:
        top *= 100_000
    return top * times * IN_RUPEES[money]


# Hard rule, 30 December 2026: an ad must be less than 90 days old on the day it is added to the sheet. An ad with no date is kept.
# The age is judged that one day only. A job already on the sheet stays when it later passes 90 days, and is never removed for its age.
MAX_AGE_DAYS = 90


def too_old(posted, added=None):
    """True when the posting date (2026-12-29, or a sheet formula with DATE(2026,12,29)) was MAX_AGE_DAYS or more before the day the job is added (today by default)."""
    day = re.search(r"(20\d\d)[-,/](\d{1,2})[-,/](\d{1,2})", str(posted or ""))
    if not day:
        return False
    try:
        return ((added or datetime.date.today()) - datetime.date(*map(int, day.groups()))).days >= MAX_AGE_DAYS
    except ValueError:
        return False


def found_day(found):
    """The sheet's Found cell ("29th Dec") as a date: the latest such day that is not in the future. None when it cannot be read."""
    m, today = re.match(r"(\d{1,2})(?:st|nd|rd|th) ([A-Z][a-z]{2})$", found or ""), datetime.date.today()
    for year in (today.year, today.year - 1) if m else ():
        try:
            day = datetime.datetime.strptime(f"{m[1]} {m[2]} {year}", "%d %b %Y").date()
        except ValueError:
            continue
        if day <= today:
            return day


def full_time_share(employment_type):
    """The part of a 40-hour week the job takes. Part-time with no hours given counts as 20 hours; the low end of a range is used."""
    kind = employment_type or ""
    hours = re.search(r"(\d+)(?:\s*(?:to|-|–)\s*\d+)?\s*hours (?:a|per) (week|month)", kind, re.I)
    if hours:
        return min(1, int(hours[1]) / (40 if hours[2].lower() == "week" else 173))
    return 0.5 if re.search(r"part.?time|fractional", kind, re.I) and not re.search(r"full.?time", kind, re.I) else 1


def below_floor(pay, employment_type=""):
    """True when the stated pay, at full-time hours, is under the floor. Hourly and yearly figures are already full-time rates."""
    amount = rupees_a_year(pay)
    if amount is None:
        return False
    if not re.search(r"(per|an|a|/) ?(hour|hr|year|yr|annum)\b|\bLPA\b|yearly|annual", pay, re.I):
        amount /= full_time_share(employment_type)
    return amount < FLOOR_INR


# Two tabs with the same columns. A company based in India, or run mainly from India, goes on the Indian tab; every other company on the Global tab.
# Where the company is based decides, not where the job may be done: a foreign company hiring in India is Global. Look up a company you do not know,
# add it here if it is Indian, and use the Global tab when it cannot be found.
TABS = {"global": "Global Companies", "indian": "Indian Companies"}
INDIAN_COMPANIES = set("""
Anecdotes; Athena Infonomics; brandzax; Delnie; Emeritus; GTMX Ventures; Knowlarity; KOLPlanet; Newgenmax; NGSAA; ps & co; Pulse Solutions; PushOwl; shrads;
The Apprentice Project; what if design; Wishup;
CA Monk; CallHippo; Darkrange; R3 Consultant; Shivaro New York;
Adalat AI; Affclix; Agnost AI; Akomi; Aziro Technologies; Blazly; Bureau; Cenara; Climate Collective Foundation; CloudKeeper; Crea8; Deft; DNA Growth;
Eloelo; Emitrr; FovndX; FyerX Global; Gravity; Hirezy.ai; IndieFolio Network; INSIDEA; iProfit; ITC; Lab0; Loop Subscriptions; Magi;
Magure; misspoppins; Monk Commerce; NestifyTech Solutions; NOCT; Pepagora; Phinite AI; Realfast; Refold AI; SigNoz; SocylBuzz; Solo Network;
SpotDraft; Sprinto; SuperAudit AI; Swades AI; SysTechCare Support; Technoidentity; TechStyle Ventures; The Convergence Foundation; Toddle; Tolication;
Triveous; Vellko Media; Vihara; Weekday; Whiplr
""".replace("\n", " ").strip().lower().split("; "))
INDIAN_BOARDS = re.compile(r"iimjobs\.com|cutshort\.io|hirist\.tech|instahyre\.com", re.I)


def tab_for(company, link="", pay=""):
    """The tab a job goes on. An unnamed employer counts as Indian when it pays in rupees or advertises on an India-only board."""
    name = re.sub(r" \(via.*", "", company or "").strip()
    indian = name.lower() in INDIAN_COMPANIES or (name == "NA" and bool(INDIAN_BOARDS.search(link) or re.search(r"₹|\bINR\b|lakh|\bLPA\b", pay)))
    return TABS["indian" if indian else "global"]


COLUMNS = ["Found", "Age", "India Eligible", "Job Link", "Company", "Role", "Employment Type", "Pay", "Red Flags", "Green Flags", "Notes"]
HOURS = re.compile(r"time ?zone|\b(US|UK|EU|European|American|Pacific|Eastern|evening|night|working) (time|hours|shift)|overlap|\bP[SD]?T\b|\bE[SD]T\b|\bCET\b|\d ?(am|pm)\b", re.I)
# Fully remote means anywhere in the country. An ad that makes you live in a named city is not remote, so it stays off the sheet.
CITY_BOUND = re.compile(r"must (?:live|be based|be located|be|reside) in\b|only if you (?:are based|live) in\b|(?:have|need) to live in\b", re.I)
UNSURE = re.compile(r"no country|not found|may be|unclear|could not|unchecked|not clear|no word on", re.I)


# "Wants 6 to 10 years" says nothing: the note must say years of what ("Wants 6 to 10 years of product management experience").
BARE_YEARS = re.compile(r"\byears?\b(?!\s+(?:of\s+(?!experience)|(?:running|leading|owning|managing|selling|signing|building|marketing|doing|as|in)\s+\w))", re.I)
LATER_YEARS = re.compile(r"(?<!\ba )(?<!\bper )(?<!\bthe )\byears?\b", re.I)  # not "$1M a year" or "40% of the year"
# When the ad does not name the employer, Company is exactly NA. No recruiter's name, no "client", no description.
NO_EMPLOYER = re.compile(r"\bclient\b|not named|not given|unnamed|undisclosed|confidential|hidden company|\bjobgether\b|\b(company|firm|brand|agency|platform|startup) \(", re.I)


def bare_years(text):
    """The first part of a note that gives years without saying years of what, or None."""
    for part in re.split(r";", text or ""):
        first = LATER_YEARS.search(part)
        if first and re.search(r"\d", part[:first.start()]) and BARE_YEARS.match(part, first.start()):
            return part.strip()
    return None


def check_row(row):
    """Every reason a row may not go on the sheet as written. An empty list means it is fine."""
    bad = []
    if len(row) != len(COLUMNS):
        return [f"needs {len(COLUMNS)} cells, has {len(row)}"]
    r = dict(zip(COLUMNS, map(str, row)))
    bad += [f"{c} is empty" for c in COLUMNS if not r[c].strip()]
    if not re.fullmatch(r"\d{1,2}(st|nd|rd|th) [A-Z][a-z]{2}", r["Found"]): bad.append("Found must look like 29th Dec")
    d = r["Age"]                 # a number that counts itself up, or NA. No words.
    if not (d == "NA" or re.fullmatch(r"=TODAY\(\)-DATE\(\d{4},\d{1,2},\d{1,2}\)", d)): bad.append("Age must be =TODAY()-DATE(y,m,d) or NA")
    if too_old(d, found_day(r["Found"])): bad.append(f"was {MAX_AGE_DAYS} days old or more on the day it was found")
    if r["India Eligible"] not in ("Yes", "Unclear"): bad.append("India Eligible must be Yes or Unclear")
    if not r["Job Link"].startswith("http") or any(x in r["Job Link"].lower() for x in NEVER_USE): bad.append("bad Job Link")
    if re.search(r"\d", r["Pay"]) and not re.search(r"\b(per|an?) (hour|day|week|month|year|project)|\bLPA\b", r["Pay"]): bad.append("Pay must say per hour, week, month or year")
    if below_floor(r["Pay"], r["Employment Type"]): bad.append("pay is below 20 lakh a year at full-time hours")
    if bare_years(r["Red Flags"]): bad.append(f"say years of what: {bare_years(r['Red Flags'])}")
    if NO_EMPLOYER.search(r["Company"]): bad.append("the ad does not name the employer, so Company must be NA")
    if CITY_BOUND.search(f"{r['Red Flags']} {r['Notes']}"): bad.append("you must live in a named place, so it is not remote: leave it off")
    if HOURS.search(r["Red Flags"]): bad.append("working hours are never a red flag")
    if UNSURE.search(r["Red Flags"]): bad.append("doubts go under Notes, not Red Flags")
    if r["India Eligible"] == "Unclear" and r["Notes"] == "None": bad.append("Unclear needs its reason under Notes")
    if any("—" in str(c) for c in row): bad.append("em dash")
    return bad
