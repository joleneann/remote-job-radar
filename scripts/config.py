"""Where you live and which sections of each job site to read. What counts as a match is in rules.py.

Nothing here drops a job. The place names below are only used by judge.py to write a note beside each ad.
"""
import re

HOME_COUNTRY = "India"          # used by 4dayweek.io and Workable
HOME_COUNTRY_CODE = "IN"        # ISO code, used by Himalayas

# place names that include you, so an ad naming one of them is noted as open
OPEN_TO = ["india", "apac", "asia", "asia-pacific", "asia pacific", "south asia"]

# ---------------------------------------------------------------- sections of each job site
JOBICY_GEOS = ["anywhere", "apac"]                         # jobicy.com/api/v2/remote-jobs?get=locations
WWR_CATEGORIES = ["remote-sales-and-marketing-jobs", "remote-product-jobs", "remote-customer-support-jobs", "remote-management-and-finance-jobs"]       # We Work Remotely RSS sections
RWFA_CATEGORIES = ["remote-sales-and-marketing-jobs", "remote-product-jobs", "remote-customer-support-jobs", "remote-management-and-finance-jobs"]      # Real Work From Anywhere RSS sections
JOBICY_INDUSTRIES = ["marketing", "management"]            # jobicy.com/api/v2/remote-jobs?get=industries
FOURDAYWEEK_CATEGORIES = "marketing,operations"            # 4dayweek.io categories
REMOTEOK_TAGS = ["marketing", "growth"]                    # must exist: check remoteok.com/api?tag=<word>

# ---------------------------------------------------------------- place names, for judge.py's notes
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
US_OPEN = bool({"united states", "usa", "us"} & _open)


def words(items):
    """Case-insensitive regex matching any item as a whole word (letters on either side don't count)."""
    return re.compile(r"(?<![a-z])(" + "|".join(sorted(items, key=len, reverse=True)) + r")(?![a-z])", re.I)


BLOCKED_RE = words(BLOCKED)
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


def plain_text(html_text, limit=30000):
    """Job description HTML to plain text, capped so CSV files stay small."""
    import html as _html
    t = re.sub(r"<[^>]+>", " ", _html.unescape(_html.unescape(html_text or "")))
    return re.sub(r"\s+", " ", t).strip()[:limit]
