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
]
# ...and is removed if it contains any of these, even when it matched TITLE_KEEP.
TITLE_DROP = [
    "account executive", r"sales (manager|director|representative|lead)", r"\bsdr\b", r"\bbdr\b",
    r"engineer(?!ing manager)", "developer", "designer", r"intern\b", "junior", "entry", "trainee",
    "associate", "data scientist", "analyst", "accountant", "recruiter", "talent acquisition", "legal",
    "counsel", "representative", "student", "assistant", "talent community", "accelerator program",
    "business development", "account manager", "specialist", "coordinator", r"\bva\b", "virtual assistant",
]
# Titles that survive TITLE_DROP anyway.
TITLE_DROP_EXCEPT = [r"(growth|gtm|marketing) engineer"]
# A product manager title stays only if it also contains one of these.
PRODUCT_TITLE_OK = ["growth", "activation", "retention", "monetization", "monetisation", "lifecycle",
                    "onboarding", "conversion", "funnel", "experiment"]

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

WWR_CATEGORIES = ["remote-sales-and-marketing-jobs"]       # We Work Remotely RSS sections
RWFA_CATEGORIES = ["remote-sales-and-marketing-jobs"]      # Real Work From Anywhere RSS sections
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
    "bangalore", "bengaluru", "mumbai", "delhi", "manila", "sao paulo", "federal",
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
    r"|(?<![a-z])(" + _blocked_alt + r")-based\b", re.I)
HOURS_RE = words(HOURS_FLAG)
TITLE_KEEP_RE = re.compile("|".join(TITLE_KEEP), re.I)
TITLE_DROP_RE = re.compile("|".join(TITLE_DROP), re.I)
TITLE_DROP_EXCEPT_RE = re.compile("|".join(TITLE_DROP_EXCEPT), re.I)
PRODUCT_TITLE_OK_RE = re.compile("|".join(PRODUCT_TITLE_OK), re.I)


def title_dropped(title):
    """True if the title matches TITLE_DROP and none of TITLE_DROP_EXCEPT."""
    return bool(TITLE_DROP_RE.search(title)) and not TITLE_DROP_EXCEPT_RE.search(title)
