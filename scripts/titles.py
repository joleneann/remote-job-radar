"""The job titles every source searches for. Edit this one file to change roles.

Groups keep each careers-page (ATS) search under Google's 32-word limit.
"""

TITLE_GROUPS = {
    "gtm": ["GTM engineer", "go-to-market engineer", "growth engineer", "revops", "revenue operations",
            "GTM operations", "marketing operations"],
    "growth": ["head of growth", "growth lead", "growth manager", "growth marketing", "growth product",
               "lifecycle", "retention", "demand generation", "performance marketing"],
    "marketing": ["head of marketing", "VP marketing", "director of marketing", "product marketing",
                  "marketing lead"],
}

TITLES = [t for group in TITLE_GROUPS.values() for t in group]

# Remote OK tag search: of the target words, only these tags exist on Remote OK
REMOTEOK_TAGS = ["marketing", "growth"]
