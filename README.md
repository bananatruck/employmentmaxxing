# Employmentmaxxing

A job board that runs on your own computer, for CS students looking for US internships, co-ops and first jobs in AI, software, data and quantum.

It reads 151 company job boards, six student-run lists on GitHub and the newest "Who is hiring?" thread on Hacker News. It drops what a student cannot use, and shows the rest in one feed with dates, filters, a match score and a board for your applications.

Website, with a searchable snapshot of the company board jobs: https://bananatruck.github.io/employmentmaxxing/

![The job feed, sorted by match](docs/feed.png)

## What it does

- **Reads company boards directly.** The boards are public pages on Greenhouse, Lever, Ashby and Workday. Each one in [`backend/data/boards.json`](backend/data/boards.json) was checked to be live in December 2026. Add your own in `backend/data/ats_overrides.json`. BambooHR boards work too.
- **Keeps early-career jobs.** Internships, co-ops, new grad jobs, and full-time jobs that ask for two years or less. Senior, lead, staff and manager titles are dropped, and so are full-time jobs that do not say how many years they want.
- **Keeps US jobs.** A posting is dropped when its place names another country. A place it does not recognise is kept.
- **Closes jobs that are gone.** A job that leaves its company board or GitHub list is closed at the next update. Each update also opens 200 other links and closes the ones that answer "gone".
- **Merges duplicates** found in more than one place.
- **Scores a job against your profile** out of 100, from up to seven factors: skills, degree, level, nice-to-have skills, how sought after the company is, place, and Gemini's view if you add a key. It is an estimate, not your chance of being hired. A factor that is not known is left out, and a posting that names no skills gets no score. Most jobs from the GitHub lists have only a title, so most of them have no score.
- **Tracks applications** in six columns, from Interested to Offer or Rejected.

One update on 29 December 2026 took about seven minutes and left about 5,000 open jobs, about 2,600 of them posted in the last 30 days.

## What it leaves out on purpose

Defence contractors, and jobs that require US citizenship or a security clearance. This is on by default. Turn either off with `EXCLUDE_DEFENSE=false` or `EXCLUDE_CITIZENSHIP_REQUIRED=false`.

## Run it

You need Python 3.11 or newer.

```bash
git clone https://github.com/bananatruck/employmentmaxxing.git
cd employmentmaxxing/backend
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python main.py
```

Open http://localhost:8000 and choose **Update now**. The first update takes several minutes. After that it updates every six hours while the server is running.

Then add your skills under **Profile** to get match scores.

Settings are optional. They are listed in [`backend/.env.example`](backend/.env.example).

## Your data

Your profile, applications and jobs are in one file, `backend/employmentmaxxing.db`. There is no account and no tracking, and the page loads nothing from other websites. The server answers only to your own computer, because it has no login.

If you add a Gemini key, postings are sent to Google together with your skills, degree, graduation year and notes. Your name and university are not sent.

## How it treats the sites it reads

It follows each site's `robots.txt`, sends one request at a time to a host with at least a second between them, waits when a server asks it to, and says who it is. The code is in [`backend/scrapers/http.py`](backend/scrapers/http.py).

LinkedIn, Indeed and Glassdoor forbid automated searches, so they are not read. An old JobSpy scraper for them is still in the code. It is off, its package is not installed, and none of the rules above apply to it.

## Limits

- It reads titles and text with word lists. It will sometimes keep a job it should drop, or the other way round.
- Company boards that only work in a browser cannot be read.
- It has no login, so do not put it on a public server.

## Tests

```bash
cd backend
./venv/bin/pip install -r requirements-dev.txt
./venv/bin/python -m pytest -q tests
```

## Layout

| Folder | What is in it |
|---|---|
| `backend/scrapers` | The sources, link checks and merging |
| `backend/analysis` | Job type, skills and the match score |
| `backend/utils` | What is let in: place, level and exclusions |
| `backend/routes` | The API that the page uses |
| `frontend` | The page, in plain HTML, CSS and JavaScript |
| `site` | The project's website |

Built with FastAPI, SQLite, APScheduler, httpx, Beautiful Soup and RapidFuzz.

## License

[MIT](LICENSE)
