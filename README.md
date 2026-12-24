# Job Market Analyzer

A full-stack app that collects open jobs from companies' own public job feeds, stores them in one consistent shape, and lets you search them by title, location and skill.

**Tech:** Python, Flask, SQLAlchemy, SQLite, React (Vite), Docker

## How it works

1. You enter a job title and location and press **Scrape**.
2. The backend asks every company in `Backend/companies.json` for its open jobs. These companies publish their jobs through Greenhouse, Lever or Ashby, which offer them as JSON with **no API key and no cost**.
3. Each feed names its fields differently, so `scraper.py` converts them all to one shape, and picks out skills such as Python or SQL from each description.
4. Matching jobs are saved. Each has a unique `job_id`, so scraping again updates a job instead of adding it twice.
5. The React page shows the saved jobs, newest first.

If no feed can be reached, the app shows a few made-up jobs so that it can still be demonstrated. Each is marked **Sample data, not a real job**, and they are deleted as soon as a real scrape works.

## Run it

You need Python 3.10 or newer and Node.js 20 or newer. In one terminal:

```bash
cd Backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python init_db.py                # creates an empty database
python app.py
```

In a second terminal:

```bash
cd Frontend/my-react-app
npm install
npm run dev
```

Then open http://localhost:5173.

### Or with Docker

```bash
docker compose up --build
```

Then open http://localhost:8080.

## Add a company

Look at the address of the company's job page and add a line to `Backend/companies.json`:

| Job page address | `feed` | `board` |
| --- | --- | --- |
| `job-boards.greenhouse.io/NAME` | `greenhouse` | `NAME` |
| `jobs.lever.co/NAME` | `lever` | `NAME` |
| `jobs.ashbyhq.com/NAME` | `ashby` | `NAME` |

Only companies in that file are searched. This is not a search of every job site.

## API

| Request | What it does |
| --- | --- |
| `GET /api/jobs?q=&location=&skill=&page=&per_page=` | Search saved jobs |
| `POST /api/scrape` with `{"query", "location", "results_wanted", "hours_old"}` | Fetch and save new jobs |

## Tests

```bash
cd Backend
python -m pytest
```

The tests use saved example replies, so they need no internet connection.
