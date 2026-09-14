# remote-job-radar

A weekly pipeline that finds senior growth, GTM and marketing jobs that are genuinely remote and open to someone based in India, then drops everything that only looks remote.

Most "remote" searches return roles that are hybrid, on-site, or locked to one country. This pulls from job board feeds and from company careers pages, checks each job's own data, and keeps a single queue ordered by when each job was found.

## How it works

| Script | What it does |
|---|---|
| `scripts/pull_himalayas.py` | Senior growth, marketing, GTM and RevOps roles from the Himalayas public API, filtered to jobs that accept India. |
| `scripts/pull_boards.py` | Free feeds from We Work Remotely, Real Work From Anywhere, Jobicy, Remote OK, Working Nomads, 4dayweek.io and Remotive. Keeps jobs open worldwide or to India/APAC. |
| `scripts/search_ats.py` | Google search (via Serper) for past-week jobs on company careers pages: Greenhouse, Lever, Ashby, Workable, Rippling, Breezy, Recruitee, SmartRecruiters, Teamtailor, Personio and Dover. Each result is then checked against the careers system's own data. |
| `scripts/companies_from_jobs.py` | Merges every source, removes duplicates and titles outside the target roles, and writes the apply queue ordered by date found. |
| `scripts/weekly_refresh.py` | Runs everything and writes `new-jobs-<date>.csv` with only the jobs not seen in earlier runs. |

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

## Sources

Job data comes from [Himalayas](https://himalayas.app), [We Work Remotely](https://weworkremotely.com), [Real Work From Anywhere](https://www.realworkfromanywhere.com), [Jobicy](https://jobicy.com), [Remote OK](https://remoteok.com), [Working Nomads](https://www.workingnomads.com), [4dayweek.io](https://4dayweek.io), [Remotive](https://remotive.com) and company careers pages. Every job links back to its original posting. Listings are not republished.
