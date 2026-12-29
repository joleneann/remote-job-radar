"""Your settings. Edit this file only: job titles, where you live, and which job site sections to pull.

Everything below the "derived" line is built from these settings. You shouldn't need to touch it.
"""
import re

# =====================================================================================
# 1. JOB TITLES
# =====================================================================================

# What to search for. Himalayas searches every title; the ATS search (Greenhouse, Lever,
# Ashby...) runs one Google search per group per careers site, so keep each group to about
# 5 to 9 titles (Google reads only the first 32 words of a query).
TITLE_GROUPS = {
    "gtm": ["GTM engineer", "go-to-market engineer", "growth engineer", "revops", "revenue operations",
            "GTM operations", "marketing operations"],
    "growth": ["head of growth", "growth lead", "growth manager", "growth marketing", "growth product",
               "lifecycle", "retention", "demand generation", "performance marketing"],
    "marketing": ["head of marketing", "VP marketing", "director of marketing", "product marketing",
                  "marketing lead"],
}

# Job sites with no title search return whole sections, so titles are matched afterwards.
# A title stays if it contains any of these words (regex allowed; use \b around short words).
TITLE_KEEP = [
    "growth", "marketing", "marketer", "lifecycle", r"go.to.market", r"\bgtm\b", "revops", "revenue op",
    "demand gen", "acquisition", "activation", "retention", r"\bcrm\b", "user research", "ux research",
    "consumer insight", "market research", "brand", "community", "monetization", "monetisation",
    "chief of staff", "general manager", r"founder.?s office", "media buy", "ads manager",
    r"paid (social|search|media)", "performance", "affiliate", r"\bugc\b", r"\bseo\b", "revenue strategy",
    "onboarding manager",
    # added 29 Dec 2026: titles the shorter list threw out
    "funnel", "expansion", "creative strateg", r"head of creative", "conversion", r"\bcro\b", "viral", "referral", "virality", "influencer", "creator",
    "new markets?", "international", "launch", "positioning", "partnerships?", "customer insights?", "distribution (lead|strategy)", "copywriter",
    "fractional", "communications", "demand", "pricing", r"\bcmo\b", r"\bcgo\b", r"\bcco\b", "chief (growth|marketing|commercial|customer)",
    # second pass, from reading every rejected title
    r"\baeo\b", r"\bgeo\b", "ai search", "search engine optimi", "content", r"\babm\b", "account.based", "campaign", "narrative", "evangelist",
    "storytell", "country manager", "market (lead|manager|insights?)", r"insights? (&|and|manager|lead|director|strateg)", "commercial (director|lead|manager|strateg)",
    "strategy (manager|lead|director|&|and)", r"(head|director|vp) of (strategy|content|e-?commerce|creative|digital|customer)", "e-?commerce (lead|director|head|manager)",
    "creative director", r"social (media )?(lead|director|head|strateg|manager)", r"customer (success|experience|retention|engagement)", "digital (lead|director|strateg)",
    "editorial (lead|director)", "public relations", r"\bpr (manager|lead|director)", "events? (lead|director|marketing)",
]
# ...and is removed if it contains any of these, even when it matched TITLE_KEEP.
TITLE_DROP = [
    "account executive", r"\bsales\b", r"\bsdr\b", r"\bbdr\b",
    r"engineer(?!ing manager)", "developer", "designer", r"intern\b", "junior", "entry", "trainee",
    r"associate(?! (director|vp|vice))", "data scientist", "analyst", "accountant", "recruiter", "talent acquisition", "legal",
    "counsel", "representative", "student", "assistant", "talent community", "accelerator program",
    "business development", "account manager", r"(?<!senior )(?<!sr )(?<!sr\. )(?<!lead )specialist", "coordinator", r"content (moderator|author|reviewer)", "interpreter", "trainer", r"\bva\b", "virtual assistant",
]
# Titles that survive TITLE_DROP anyway.
TITLE_DROP_EXCEPT = [r"(growth|gtm|marketing) engineer", r"\b(senior|sr|lead)\b.*(marketing|growth|seo|content|lifecycle|crm).*specialist", r"(growth|marketing|partnerships?|brand).*\b(director|head|vp)\b",
                      r"\b(head|vp|vice president|director|chief)\b.*(growth|marketing|partnership|brand|content|community|customer)",
                      r"(freelance|contract|fractional|part.time).*(marketing|growth|seo|content|brand|lifecycle|crm)", r"(marketing|growth|seo|lifecycle|crm).*(freelance|contract|fractional|part.time)"]
# A product manager title stays only if it also contains one of these.
PRODUCT_TITLE_OK = ["growth", "activation", "retention", "monetization", "monetisation", "lifecycle",
                    "onboarding", "conversion", "funnel", "experiment"]

# Drop jobs whose published pay tops out below this (annual USD). Jobs with no published pay are kept.
# Used by the older weekly queue only. The wide search (full_sweep.py) never drops a job on pay: see rules.py.
PAY_FLOOR_USD = 80000

# Extra titles for Himalayas only (free, so no need to ration searches).
HIMALAYAS_EXTRA = ["growth", "marketing manager", "marketing director", "go to market", "GTM", "CRM", "user acquisition",
                   "head of customer success", "director of customer success", "head of partnerships", "brand marketing",
                   "content marketing", "community", "SEO", "growth product manager", "chief marketing officer",
                   "monetization", "affiliate marketing", "customer marketing", "partner marketing"]

# Himalayas seniority levels to include: Entry-level, Mid-level, Senior, Manager, Director, Executive
SENIORITY = "Senior,Manager,Director,Executive"

# =====================================================================================
# 2. WHERE YOU LIVE
# =====================================================================================

HOME_COUNTRY = "India"          # used by 4dayweek.io
HOME_COUNTRY_CODE = "IN"        # ISO code, used by Himalayas

# Place names that include you. A job limited to any of these is open to you.
# Examples: Brazil -> ["brazil", "latam", "latin america", "americas", "south america"]
#           UK     -> ["united kingdom", "uk", "uk&i", "england", "scotland", "emea"]
OPEN_TO = ["india", "apac", "asia", "asia-pacific", "asia pacific", "south asia"]

# Jobicy region slugs to pull (list them at jobicy.com/api/v2/remote-jobs?get=locations)
JOBICY_GEOS = ["anywhere", "apac"]

# Flag (not drop) jobs that mention working these hours.
HOURS_FLAG = ["est", "pst", "pacific time", "eastern time", r"us time ?zones?", "us business hours"]

# =====================================================================================
# 3. JOB SITE SECTIONS
# =====================================================================================

WWR_CATEGORIES = ["remote-sales-and-marketing-jobs", "remote-product-jobs", "remote-customer-support-jobs", "remote-management-and-finance-jobs"]       # We Work Remotely RSS sections
RWFA_CATEGORIES = ["remote-sales-and-marketing-jobs", "remote-product-jobs", "remote-customer-support-jobs", "remote-management-and-finance-jobs"]      # Real Work From Anywhere RSS sections
JOBICY_INDUSTRIES = ["marketing", "management"]            # jobicy.com/api/v2/remote-jobs?get=industries
FOURDAYWEEK_CATEGORIES = "marketing,operations"            # 4dayweek.io categories
REMOTEOK_TAGS = ["marketing", "growth"]                    # must exist: check remoteok.com/api?tag=<word>

# =====================================================================================
# derived: built from the settings above
# =====================================================================================

TITLES = [t for group in TITLE_GROUPS.values() for t in group]

# every place the filters recognise; anything here that isn't in OPEN_TO locks a job out
PLACES = [
    "united states", "usa", r"u\.s\.?", "us", "us only", "us-based", "canada", "north america", "americas",
    "latam", "latin america", "south america", "mexico", "brazil", "argentina", "colombia", "chile", "peru",
    "united kingdom", "uk", "uk&i", "england", "scotland", "ireland", "europe", "european", "eu", "emea",
    "dach", "nordics", "benelux", "cet", "germany", "france", "spain", "portugal", "netherlands", "poland",
    "italy", "switzerland", "sweden", "denmark", "norway", "finland", "belgium", "austria", "czechia",
    "romania", "turkey", "israel", "middle east", "mena", "gcc", "uae", "saudi", "africa", "south africa",
    "nigeria", "kenya", "egypt", "cis", "india", "south asia", "asia", "apac", "asia-pacific", "asia pacific",
    "singapore", "philippines", "indonesia", "malaysia", "vietnam", "thailand", "japan", "korea", "china",
    "hong kong", "taiwan", "pakistan", "bangladesh", "sri lanka", "australia", "new zealand", "anz",
    "new york", "san francisco", "seattle", "austin", "boston", "chicago", "denver", "los angeles",
    "toronto", "london", "berlin", "amsterdam", "paris", "dublin", "madrid", "barcelona", "lisbon",
    "manila", "sao paulo", "federal", "amer", "namer", "noram", "est", "pst", "iberia", "ukraine", "greece", "hungary", "bulgaria",
    "serbia", "croatia", "estonia", "lithuania", "latvia", "cyprus", "georgia", "ghana", "costa rica", "uruguay",
]
_open = {p.lower() for p in OPEN_TO}
BLOCKED = [p for p in PLACES if p not in _open and p.replace("\\", "") not in _open]
WORLDWIDE_WORDS = ["worldwide", "anywhere", "global", "international", "work from anywhere"]


def words(items):
    """Case-insensitive regex matching any item as a whole word (letters on either side don't count)."""
    return re.compile(r"(?<![a-z])(" + "|".join(sorted(items, key=len, reverse=True)) + r")(?![a-z])", re.I)


OPEN_RE = words([re.escape(p) if "\\" not in p else p for p in OPEN_TO])
OK_PLACE_RE = words([re.escape(p) for p in OPEN_TO] + WORLDWIDE_WORDS)
BLOCKED_RE = words(BLOCKED)
_blocked_alt = "|".join(sorted(BLOCKED, key=len, reverse=True))
NOT_REMOTE_TEXT_RE = re.compile(
    r"\b(hybrid|in[- ]office|on[- ]?site|onsite|commuting distance|relocate to|"
    r"days a week in (the|our) office|in our (\w+ )?office)\b"
    r"|(must|should|need to) (be based|reside|live|be located|be resident) in (the )?(" + _blocked_alt + r")(?![a-z])"
    r"|(authori[sz]ed|eligible|permitted|legally able) to work in (the )?(" + _blocked_alt + r")(?![a-z])"
    r"|(remote|work|working|located|based|live|living|reside|residing|anywhere|candidates) (with)?in (the )?(" + _blocked_alt + r")(?![a-z])(?![ /-]*(eu |pacific |eastern |central )?(time|hours|business|timezone))"
    r"|(?<![a-z])(" + _blocked_alt + r")( office)? only(?![a-z])"
    r"|open (only )?(in|to) (candidates in |residents of )?(the )?(" + _blocked_alt + r")(?![a-z])"
    r"|(?<![a-z])(" + _blocked_alt + r")-based\b", re.I)
HOURS_RE = words(HOURS_FLAG)

# ---- signs a job is limited to the US, applied unless the US is in OPEN_TO
US_OPEN = bool({"united states", "usa", "us"} & _open)
US_STATES = [
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida",
    "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine",
    "maryland", "massachusetts", "michigan", "minnesota", "mississippi", "missouri", "montana", "nebraska",
    "nevada", "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio",
    "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota", "tennessee", "texas",
    "utah", "vermont", "virginia", "washington", "west virginia", "wisconsin", "wyoming", "district of columbia",
]
US_STATE_RE = re.compile(
    r"(?<![a-z])(" + "|".join(US_STATES) + r")(?![a-z])", re.I)
US_STATE_CODE_RE = re.compile(  # "Austin, TX" or "Remote - CA"
    r"(,|-|\u2013)\s?(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|"
    r"NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b")
MORE_LOCATIONS_RE = re.compile(r"\+\s?\d+\s*more", re.I)          # "Austin, TX +24 more"
NATIONAL_RE = re.compile(r"(?<![a-z])(nationwide|national)(?![a-z])", re.I)
US_TEXT_RE = re.compile(
    r"(?<![a-z])nationwide(?![a-z])"
    r"|(do not|don't|cannot|can't|unable to|will not|won't|not able to|does not|are not able to)\s+"
    r"(currently\s+)?(offer\s+|provide\s+)?(visa\s+|employment\s+)?sponsor"
    r"|no (visa )?sponsorship"
    r"|home (location|base|address)[^.]{0,40}?(in|within) (the )?(u\.?s\.?a?|united states|us or canada|canada)"
    r"|401\s?\(?k\)?", re.I)
UNKNOWN_WHERE = "not stated, check"


def plain_text(html_text, limit=30000):
    """Job description HTML to plain text, capped so CSV files stay small."""
    import html as _html
    t = re.sub(r"<[^>]+>", " ", _html.unescape(_html.unescape(html_text or "")))
    return re.sub(r"\s+", " ", t).strip()[:limit]


def lock_reason(location, text="", title=""):
    """Why a job is not open to you, or None. Checks the location field, the title and the job text."""
    loc, txt = (location or "").strip(), text or ""
    place = f"{loc} {title}"
    loc_ok = bool(OK_PLACE_RE.search(place))
    # "Austin, TX +24 more": the full office list is hidden, so the shown city proves nothing.
    # Skip location checks and let the job text decide; where_label marks it for checking.
    hidden_list = bool(MORE_LOCATIONS_RE.search(loc))
    m = BLOCKED_RE.search(title if hidden_list else place)
    if m and not loc_ok:
        return f"location locked: {m.group(0)}"
    m = NOT_REMOTE_TEXT_RE.search(txt)
    if m:
        return f"text says: {m.group(0)}"
    if not US_OPEN:
        if not loc_ok and not hidden_list:
            for rx, label in ((US_STATE_RE, "US state in location"), (US_STATE_CODE_RE, "US state in location"),
                              (NATIONAL_RE, "nationwide")):
                m = rx.search(loc)
                if m:
                    return f"{label}: {m.group(0).strip()}"
        # checked even when a site tags the job with your region: tags are often wrong
        text_ok = OPEN_RE.search(txt) or re.search(r"worldwide|anywhere in the world|any country", txt, re.I)
        m = US_TEXT_RE.search(txt)
        if m and not text_ok:
            return f"US-only wording: {m.group(0).strip()}"
    return None


def where_label(location):
    """'' for worldwide, 'not stated, check' for blank or a bare 'Remote', otherwise the location as given."""
    loc = (location or "").strip()
    if re.fullmatch(r"(fully |100% )?remote( only)?|", loc, re.I):
        return UNKNOWN_WHERE
    if MORE_LOCATIONS_RE.search(loc) and not OPEN_RE.search(loc):
        return f"{loc} (full list hidden, check for {HOME_COUNTRY})"
    if re.search("|".join(WORLDWIDE_WORDS), loc, re.I) and not BLOCKED_RE.search(loc):
        return ""
    return loc


TITLE_KEEP_RE = re.compile("|".join(TITLE_KEEP), re.I)
TITLE_DROP_RE = re.compile("|".join(TITLE_DROP), re.I)
TITLE_DROP_EXCEPT_RE = re.compile("|".join(TITLE_DROP_EXCEPT), re.I)
PRODUCT_TITLE_OK_RE = re.compile("|".join(PRODUCT_TITLE_OK), re.I)


def title_dropped(title):
    """True if the title matches TITLE_DROP and none of TITLE_DROP_EXCEPT."""
    return bool(TITLE_DROP_RE.search(title)) and not TITLE_DROP_EXCEPT_RE.search(title)
