A pipeline that finds senior growth, GTM and marketing jobs that are genuinely remote and open to someone based in India, then drops everything that only looks remote.

Most "remote" searches return roles that are hybrid, on-site, or locked to one country. This pulls from remote job site APIs and from company careers pages, checks each job's own data, and keeps a single queue ordered by when each job was found.

## How it works

| Script | What it does |
|---|---|
| `scripts/titles.py` | The job titles every source searches for. |
| `scripts/pull_himalayas.py` | Searches the Himalayas public API for each title, filtered to senior roles that accept India. |
| `scripts/pull_boards.py` | Pulls the marketing and growth sections of We Work Remotely, Real Work From Anywhere, Jobicy, Remote OK and 4dayweek.io, plus Working Nomads and Remotive (no filter available). Keeps jobs open worldwide or to India/APAC. |
| `scripts/search_ats.py` | Google search (via Serper) for past-week jobs on company careers pages: Greenhouse, Lever, Ashby, Workable, Rippling, Breezy, Recruitee, SmartRecruiters, Teamtailor, Personio and Dover. Each result is then checked against the careers system's own data. |
| `scripts/companies_from_jobs.py` | Merges every source, removes duplicates and titles outside the target roles, and writes the apply queue ordered by date found. |
| `scripts/weekly_refresh.py` | Runs everything and writes `new-jobs-<date>.csv` with only the jobs not seen in earlier runs. |
| `scripts/funnel_stats.py` | Prints stage-by-stage counts for a run: jobs in, drops by reason, jobs left. |

## Telling real remote from fake remote

Each careers-page job is checked in four steps, and every kept job records why it passed:

1. **Structured remote field.** Greenhouse, Lever and Ashby expose a per-job API; other boards carry schema.org `JobPosting` data. A job marked hybrid or on-site is dropped.
2. **Location.** Kept if worldwide, India, APAC or no country is required; dropped if limited to the US, UK, EU or another country.
3. **Job text.** Dropped on phrases like "hybrid", "in-office", "must be based in", "authorized to work in the US" or "commuting distance". US-hours requirements are flagged, not dropped.
4. **Title.** Junior, analyst, specialist and coordinator roles are dropped.

## Keeping search costs low

- Small careers sites share one search instead of one each.
- Junior and hybrid titles are filtered in Python, not in the query, because Google reads only the first 32 words.
- Extra result pages are requested only while they still contain unseen jobs.
- Links already checked in an earlier run are never checked again.
- Re-running on the same day reuses that day's saved results.

A weekly run uses about 15 to 25 searches.

## Setup

Python 3.10+, standard library only.

```
echo SERPER_API_KEY=your_key > .env
py scripts/weekly_refresh.py
```

Outputs (`apply-queue.csv`, `new-jobs-<date>.csv`, `raw/`) stay local and are not committed.

## Change the job titles

**1. `scripts/titles.py`: the titles to search for**

```python
TITLE_GROUPS = {
    "gtm": ["GTM engineer", "revops", "revenue operations", ...],
    "growth": ["head of growth", "growth marketing", "lifecycle", ...],
    "marketing": ["head of marketing", "product marketing", ...],
}
REMOTEOK_TAGS = ["marketing", "growth"]
```

Himalayas searches every title in `TITLE_GROUPS`. The careers-page search runs one search per group per careers site, so keep each group to about 5 to 9 titles (Google reads only the first 32 words of a query); more groups means more Serper credits per run. `REMOTEOK_TAGS` must be tags that exist on Remote OK: check `remoteok.com/api?tag=<word>`.

**2. `scripts/pull_boards.py`: the job site categories**

The other sites have no title search, only categories. Change these to the section that fits your roles:

- Real Work From Anywhere and We Work Remotely: the `remote-sales-and-marketing-jobs` feed (other sections include `remote-product-jobs` and `remote-management-and-finance-jobs`).
- Jobicy: `industry` (list the options at `jobicy.com/api/v2/remote-jobs?get=industries`).
- 4dayweek.io: `category=` in the URL.

**3. `scripts/companies_from_jobs.py`: which titles make it into the queue**

Categories are broad, so this file keeps only titles that match your roles:

- `KEEP`: words a title must contain to stay (growth, marketing, lifecycle, revops...).
- `DROP`: words that remove a title even if it matched `KEEP` (account executive, engineer, designer, analyst...).
- `PRODUCT_OK`: a product manager title stays only if it also contains one of these words.

These are regular expressions: separate words with `|`, and use `` around short words so `seo` doesn't match inside other words. `JUNIOR` in `scripts/search_ats.py` lists title words dropped from careers-page results; remove any that match your level. `SENIORITY` in `scripts/pull_himalayas.py` accepts Entry-level, Mid-level, Senior, Manager, Director and Executive.

After editing, run `py scripts/weekly_refresh.py`, then `py scripts/funnel_stats.py` to see how many jobs each step kept and dropped. `raw/ats-checked.csv` lists every careers-page result with its reason.

## Hunting from a country other than India

The location rules are set to India. To change them:

- `scripts/pull_himalayas.py`: `"country": "IN"` (any ISO country code).
- `scripts/pull_boards.py`: `INDIA_OK` (region words that count as open to you), `geo` for Jobicy (`anywhere`, `apac`, or any slug from `?get=locations`) and `country=India` in the 4dayweek.io URL.
- `scripts/search_ats.py`: `OK_PLACE` (places that count as open to you) and `LOCKED_PLACE` (places that lock a job out; remove your own country from it).

## Sources

Job data comes from [Himalayas](https://himalayas.app), [We Work Remotely](https://weworkremotely.com), [Real Work From Anywhere](https://www.realworkfromanywhere.com), [Jobicy](https://jobicy.com), [Remote OK](https://remoteok.com), [Working Nomads](https://www.workingnomads.com), [4dayweek.io](https://4dayweek.io), [Remotive](https://remotive.com) and company careers pages. Every job links back to its original posting. Listings are not republished.
