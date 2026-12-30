Finds every open remote job that could suit you, from job boards, contractor sites and employers' own pages, and leaves the choosing to you. It ships set up for growth, go-to-market, marketing and product work from India; change that in two files.

**It never drops a job for its place or level.** Filters on those threw away good jobs, so they were removed. A script turns away only titles that are plainly another profession (nurse, driver, backend developer), beginner posts, ads already 90 days old or more on the day they are found (`MAX_AGE_DAYS`), and jobs that state pay below your floor at full-time hours (`FLOOR_INR` in `scripts/rules.py`). Ads that state no pay are kept. Everything turned away is saved so you can check it.

## Setup

You need Python 3.10 or newer. Nothing else to install, no keys, no cost.

```
git clone https://github.com/joleneann/remote-job-radar.git
cd remote-job-radar
python scripts/full_sweep.py full
```

On Windows, use `py` instead of `python`. Run it with `full` once: it reads every open job, new or old. After that, run it daily without `full`: it reads the last 48 hours on freehire.me (or since the last run, if you missed a day) plus the job sites, and on Mondays the job pages of about 50,000 employers.

Jobs land in `new-roles-<date>.csv`. Results stay on your computer and are not committed.

## Make it yours

- `scripts/rules.py`: the kinds of work to look for (`FIELDS`, `PHRASES`, `MY_WORK`), the other professions to skip (`OTHER_WORK`), and which departments to read first (`FIRST`).
- `scripts/config.py`: your country, and the sections of each job site to read.

## What it reads

- [freehire.me](https://freehire.me), which copies ads from 424 places
- Y Combinator, Work at a Startup, Wellfound, Hacker News hiring threads and 22 venture funds' job boards
- remote and marketing job boards
- contractor sites: Braintrust, Guru, Freelancer, PeoplePerHour
- employers' own pages on Greenhouse, Lever, Ashby, Workable, BambooHR, Join, Recruitee, Teamtailor, Breezy, Personio, Pinpoint and SmartRecruiters. Here it also skips jobs the employer marks as office or hybrid.

## The order you read in

The location label comes first. Nearly every job system has one, and ads marked "Remote (Global)", "Worldwide", "Anywhere", India or Asia-Pacific go to the top (`open_place` in `rules.py`). It only changes the order; it never drops a job, because many open ads carry no label.

Inside that, employers file each job under a department. Growth departments come first in the csv, then marketing, then product and customer teams, then everything else. Nothing is left out, because good jobs hide in odd places: a GTM engineering job can sit under Monetization.

Each ad also carries a note: *open* (names your region or worldwide), *check* (mixed signals), *unstated* (no place given), *elsewhere* (seems tied to another place) or *office*. These are notes, not decisions.

## Scripts

| Script | What it does |
|---|---|
| `full_sweep.py` | Runs everything and writes the csv. |
| `rules.py` | What to look for, the reading order, and the checks on a sheet row. |
| `config.py` | Your country and the job site sections. |
| `pull_*.py` | One reader for each group of sites. |
| `judge.py` | Joins every source, removes repeats and writes the note beside each ad. |
| `check_form.py "company~title"` | Shows an ad's place, pay and work-permit lines, and any work-permit question on its Greenhouse form. |
| `job_page.py`, `fill_text.py` | Fetch the full ad when a source gives only a title. |

`rules.check_row()` tests a row before it goes on a tracking sheet: eligibility is Yes or Unclear, age is a number up to 90 or NA, pay names its period, working hours are never a red flag, and anything uncertain goes under Notes.

## Sources

The company lists in `data/` come from [job-board-aggregator](https://github.com/Feashliaa/job-board-aggregator) (MIT), [ats-job-boards](https://github.com/storesignalhq/ats-job-boards) by storesignalhq ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), merged and deduplicated here) and [public-ats-job-feeds](https://github.com/jayraj0975/public-ats-job-feeds) (MIT). Job data comes from [Himalayas](https://himalayas.app), [We Work Remotely](https://weworkremotely.com), [Real Work From Anywhere](https://www.realworkfromanywhere.com), [Jobicy](https://jobicy.com), [Remote OK](https://remoteok.com), [Working Nomads](https://www.workingnomads.com), [4dayweek.io](https://4dayweek.io), [Remotive](https://remotive.com), [freehire.me](https://freehire.me), the other sites named in step 5, and company careers pages. Every job links back to its original posting. Listings are not republished.
