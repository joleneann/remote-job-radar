A pipeline that finds jobs that are genuinely remote and open to you where you live, then drops everything that only looks remote. It ships set up for senior growth, GTM and marketing roles from India; change both in one file.

Most "remote" searches return roles that are hybrid, on-site, or locked to one country. This pulls from remote job site APIs and from company careers pages, checks each job's own data, and keeps a single queue ordered by when each job was found.

## Setup

You need Python 3.10 or newer. Nothing else to install.

**1. Get the code**

```
git clone https://github.com/joleneann/remote-job-radar.git
cd remote-job-radar
```

**2. Add a free search key**

Sign up at [serper.dev](https://serper.dev) (2,500 free searches, no card) and copy your API key. Create a file called `.env` in the `remote-job-radar` folder with one line:

```
SERPER_API_KEY=your_key_here
```

The key is only used for the careers-page search. Everything else works without it.

**3. Edit `scripts/config.py`**

This sets up the weekly queue (step 4). The wide search (step 5) uses `scripts/rules.py`. It has three sections.

*Your job titles*

```python
TITLE_GROUPS = {
    "gtm": ["GTM engineer", "revops", "revenue operations", ...],
    "growth": ["head of growth", "growth marketing", "lifecycle", ...],
    "marketing": ["head of marketing", "product marketing", ...],
}
TITLE_KEEP = ["growth", "marketing", "lifecycle", ...]   # a title must contain one of these
TITLE_DROP = ["account executive", "junior", "analyst", ...]   # ...and none of these
SENIORITY = "Senior,Manager,Director,Executive"
PAY_FLOOR_USD = 80000
```

- `TITLE_GROUPS` is what gets searched. Each group is one Google search per careers site, so keep groups to 5 to 9 titles. More groups means more searches per run.
- `TITLE_KEEP` and `TITLE_DROP` decide which titles make it into your queue, since some job sites return whole sections (all of marketing, all of sales). Use `\b` around short words so `seo` doesn't match inside other words.
- `SENIORITY` accepts Entry-level, Mid-level, Senior, Manager, Director and Executive.
- `PAY_FLOOR_USD` drops jobs whose published pay tops out below it (annual USD). Jobs with no published pay are kept. Set it to 0 to keep everything.

For example, a data analyst in Brazil would set `TITLE_GROUPS = {"data": ["data analyst", "analytics engineer", "BI analyst"]}`, put `"data"` and `"analytics"` in `TITLE_KEEP`, and remove `"analyst"` and `r"engineer(?!ing manager)"` from `TITLE_DROP`.

*Where you live*

```python
HOME_COUNTRY = "India"
HOME_COUNTRY_CODE = "IN"
OPEN_TO = ["india", "apac", "asia", "asia-pacific", "south asia"]
JOBICY_GEOS = ["anywhere", "apac"]
```

- `OPEN_TO` lists every place name that includes you. A job limited to one of these stays; a job limited to any other country or region is dropped. Worldwide jobs always stay.
- Brazil: `HOME_COUNTRY = "Brazil"`, `HOME_COUNTRY_CODE = "BR"`, `OPEN_TO = ["brazil", "latam", "latin america", "south america", "americas"]`, `JOBICY_GEOS = ["anywhere", "latam"]`.
- UK: `HOME_COUNTRY = "United Kingdom"`, `HOME_COUNTRY_CODE = "GB"`, `OPEN_TO = ["united kingdom", "uk", "uk&i", "england", "scotland", "emea"]`, `JOBICY_GEOS = ["anywhere", "emea"]`.
- Jobicy region names are listed at `jobicy.com/api/v2/remote-jobs?get=locations`. If your country isn't in the built-in place list (`PLACES`, near the bottom of the file), add it there too.

*Job site sections*

```python
WWR_CATEGORIES = ["remote-sales-and-marketing-jobs"]
RWFA_CATEGORIES = ["remote-sales-and-marketing-jobs"]
JOBICY_INDUSTRIES = ["marketing", "management"]
FOURDAYWEEK_CATEGORIES = "marketing,operations"
REMOTEOK_TAGS = ["marketing", "growth"]
```

Pick the sections that match your roles. We Work Remotely and Real Work From Anywhere also have `remote-product-jobs`, `remote-design-jobs`, `remote-customer-support-jobs`, `remote-management-and-finance-jobs` and developer sections. Jobicy industries are listed at `jobicy.com/api/v2/remote-jobs?get=industries`. Remote OK tags must already exist: check `remoteok.com/api?tag=<word>`.

**4. Run it**

```
python scripts/weekly_refresh.py
```

On Windows, use `py` instead of `python`. Your jobs land in `apply-queue.csv`, newest first. Each later run also writes `new-jobs-<date>.csv` with only the jobs you haven't seen. To see what each step kept and dropped:

```
python scripts/funnel_stats.py
```

**5. The wide search (free, no key)**

```
python scripts/full_sweep.py full
python scripts/full_sweep.py
```

Run it with `full` once to read every open job, whatever its age. After that, run it daily: it reads the last 48 hours on freehire.me (or since the last run, if you missed a day) plus the job sites, and on Mondays the job pages of about 50,000 employers. It reads:

- [freehire.me](https://freehire.me), which copies ads from 424 places
- Y Combinator, Work at a Startup, Wellfound, Hacker News hiring threads and 22 venture funds' job boards
- remote and marketing job boards
- contractor sites: Braintrust, Guru, Freelancer, PeoplePerHour
- employers' own pages on Greenhouse, Lever, Ashby, Workable, BambooHR, Join, Recruitee, Teamtailor, Breezy, Personio, Pinpoint and SmartRecruiters

The wide search has its own rules, in `scripts/rules.py`. **It never drops a job for its place, pay, level or age.** A script turns away only titles that are plainly another profession (nurse, driver, backend developer) or a beginner post, and saves each one in `raw/rejected-*.json` so you can check them. On employers' own pages it also skips jobs the employer marks as office or hybrid. Everything else goes to `new-roles-<date>.csv` for you to read. The *open*, *check*, *unstated*, *elsewhere* and *office* groups are notes about the ad, not decisions.

`rules.check_row()` tests a row before it goes on a tracking sheet: eligibility is Yes or Unclear, age is a number or NA, pay names its period, working hours are never a red flag, and anything uncertain goes under Notes.

Before applying, run `python scripts/check_form.py "company~title"`: it shows the ad's location lines and any work-permit question on its Greenhouse form, which often gives away a country limit the ad leaves out.

`raw/ats-checked.csv` lists every careers-page result with the reason it was kept or dropped. Run it once, or schedule `weekly_refresh.py` to run every week. Outputs stay on your computer and are not committed.

## How it works

| Script | What it does |
|---|---|
| `scripts/config.py` | Your titles, location and job site sections. |
| `scripts/pull_himalayas.py` | Searches the Himalayas public API for each title, limited to your country and seniority. |
| `scripts/pull_boards.py` | Pulls your sections of We Work Remotely, Real Work From Anywhere, Jobicy, Remote OK and 4dayweek.io, plus Working Nomads and Remotive (no filter available). Keeps jobs open worldwide or to a place that includes you. |
| `scripts/search_ats.py` | Google search (via Serper) for past-week jobs on company careers pages: Greenhouse, Lever, Ashby, Workable, Workday, Rippling, Breezy, Recruitee, SmartRecruiters, Teamtailor, Personio and Dover. Each result is then checked against the careers system's own data. |
| `scripts/companies_from_jobs.py` | Merges every source, removes duplicates and titles outside your roles, and writes the apply queue ordered by date found. |
| `scripts/recheck_all.py` | Rechecks every job ever found against the current filters and each job's live page, dropping jobs no longer listed. Writes `all-jobs-kept.csv` and `all-jobs-checked.csv` (every job with its reason). |
| `scripts/weekly_refresh.py` | Runs everything and writes `new-jobs-<date>.csv` with only the jobs that pass every filter and weren't seen in earlier runs. |
| `scripts/rules.py` | The wide search's rules: what is searched for, the one kind of title a script may turn away, and the checks on a sheet row. |
| `scripts/full_sweep.py` | Runs the wide free search (step 5) and writes `new-roles-<date>.csv`. |
| `scripts/pull_freehire.py` | Reads freehire.me: every open ad, or the last 48 hours. |
| `scripts/pull_more_sites.py` | Reads more job boards and contractor sites. |
| `scripts/pull_more_ats.py` | Reads employers' pages on eight more hiring systems. |
| `scripts/pull_company_boards.py` | Reads every company in `data/` on Greenhouse, Lever and Ashby, plus Workable and Hacker News. Paced, and picks up where it stopped. |
| `scripts/pull_fund_boards.py`, `scripts/pull_yc.py` | Venture fund portfolio boards in `data/fund-boards.txt`, and Y Combinator jobs. |
| `scripts/judge.py` | Sorts every role by how open it is to you and keeps the reason. |
| `scripts/check_form.py` | Location, pay and work-permit lines for one role. |
| `scripts/funnel_stats.py` | Prints stage-by-stage counts for a run: jobs in, drops by reason, jobs left. |

## Telling real remote from fake remote

These checks belong to the weekly queue (step 4). The wide search notes the same signs but drops nothing on them.

Every job, from every source, goes through the same checks. Job sites' own location tags are not trusted on their own.

1. **Structured remote field.** Greenhouse, Lever, Ashby and Workday expose a per-job API; other careers sites carry schema.org `JobPosting` data. A job marked hybrid, on-site or flex is dropped.
2. **Location.** Kept if worldwide or open to a place in `OPEN_TO`. Dropped if limited to anywhere else, including US state names or codes ("Austin, TX") and "nationwide". A blank location or a bare "Remote" is treated as unknown, never as worldwide, and marked "not stated, check".
3. **Job text, on every source.** The full description is read, including jobs from Himalayas and the job site feeds. Dropped on "hybrid", "in-office" or "commuting distance", on "must be based in", "remote within" or "authorized to work in" followed by a place that isn't yours, and on US-only signs: "we do not sponsor", "home location in the US or Canada", 401(k) and "nationwide". The US-only signs don't apply when the text names your region or worldwide, or when the US is in `OPEN_TO`. Time-zone requirements are flagged, not dropped.
4. **Office lists.** A location like "Austin, TX +24 more" hides the full list, so it isn't dropped: the job text decides, and the location is marked to check for your country.
5. **Title and pay.** Titles matching `TITLE_DROP` are dropped. Published pay below `PAY_FLOOR_USD` is dropped; unpublished pay is kept.
6. **Still listed.** `recheck_all.py` reloads every job ever found and drops the ones no longer listed.

## Keeping search costs low

- Small careers sites share one search instead of one each.
- Titles are filtered in Python, not in the query, because Google reads only the first 32 words.
- Extra result pages are requested only while they still contain unseen jobs.
- Links already checked in an earlier run are never checked again.
- Re-running on the same day reuses that day's saved results.

With the default three title groups, a run uses about 15 to 25 searches.

## Sources

The company lists in `data/` come from [job-board-aggregator](https://github.com/Feashliaa/job-board-aggregator) (MIT), [ats-job-boards](https://github.com/storesignalhq/ats-job-boards) by storesignalhq ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), merged and deduplicated here) and [public-ats-job-feeds](https://github.com/jayraj0975/public-ats-job-feeds) (MIT). Job data comes from [Himalayas](https://himalayas.app), [We Work Remotely](https://weworkremotely.com), [Real Work From Anywhere](https://www.realworkfromanywhere.com), [Jobicy](https://jobicy.com), [Remote OK](https://remoteok.com), [Working Nomads](https://www.workingnomads.com), [4dayweek.io](https://4dayweek.io), [Remotive](https://remotive.com), [freehire.me](https://freehire.me), the other sites named in step 5, and company careers pages. Every job links back to its original posting. Listings are not republished.
