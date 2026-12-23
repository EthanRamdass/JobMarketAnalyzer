"""Fetch open jobs from companies' public job feeds.

Many companies run their careers page on Greenhouse, Lever or Ashby. Each of
those publishes a company's open jobs as JSON at a public address, so no API
key or payment is needed. The companies to check are listed in companies.json.
"""
import html
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

HERE = Path(__file__).parent
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "JobMarketAnalyzer (student project)"}

# Skill name -> pattern that finds it in a job description.
# Case matters, so that "React" is found but "react quickly" is not.
SKILLS = {
    "Python": r"\bPython\b",
    "Java": r"\bJava\b",
    "JavaScript": r"\bJavaScript\b",
    "TypeScript": r"\bTypeScript\b",
    "C++": r"\bC\+\+",
    "C#": r"\bC#",
    # "Go" is also an ordinary word, so only count it in a list of languages.
    "Go": r"\bGolang\b|\bGo(?=[,/)])",
    "Rust": r"\bRust\b",
    "SQL": r"\bSQL\b",
    "React": r"\bReact\b",
    "Node.js": r"\bNode\.js\b",
    "AWS": r"\bAWS\b",
    "Docker": r"\bDocker\b",
    "Kubernetes": r"\bKubernetes\b",
    "Linux": r"\bLinux\b",
    "Git": r"\bGit\b",
}


# ---------- small helpers ----------

def find_skills(text):
    return [name for name, pattern in SKILLS.items() if re.search(pattern, text)]


def html_to_text(markup):
    return BeautifulSoup(markup or "", "html.parser").get_text(" ", strip=True)


def parse_date(value):
    """Turn an ISO date string into a UTC datetime, or None if there isn't one."""
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


def title_matches(title, query):
    """True if every search word is in the title, allowing simple endings.

    "engineer" also finds "Engineering" and "intern" finds "Internship", but
    "intern" does not find "Internal".
    """
    return all(
        re.search(rf"(?<!\w){re.escape(word)}(s|ing|ship|ships)?(?!\w)", title, re.IGNORECASE)
        for word in query.split()
    )


def location_terms(location):
    """"New York, NY" -> ["new york", "nyc"]. An empty location means anywhere."""
    city = (location or "").split(",")[0].strip().lower()
    if city in ("new york", "new york city", "nyc"):
        return ["new york", "nyc"]
    return [city] if city else []


def location_matches(job_location, location):
    terms = location_terms(location)
    return not terms or any(term in job_location.lower() for term in terms)


def make_job(source, board, job_id, company, title, location, url, date_posted, description_html):
    """Every feed names its fields differently. This is the one shape we store."""
    return {
        "job_id": f"{source}:{board}:{job_id}",
        "source": source,
        "company": company,
        "title": title.strip(),
        "location": location,
        "url": url,
        "date_posted": date_posted,
        "description_html": description_html,
    }


def add_details(job):
    """Turn the HTML description into plain text and look for skills in it.

    This is the slowest step, so it only runs on jobs that matched the search.
    """
    job["description"] = html_to_text(job.pop("description_html"))
    job["tags"] = find_skills(job["description"])
    return job


# ---------- one function per feed ----------

def get_json(url, **params):
    response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def fetch_greenhouse(company, board):
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", content="true")
    return [
        make_job(
            "greenhouse", board, job["id"], company, job["title"],
            location=(job.get("location") or {}).get("name") or "",
            url=job["absolute_url"],
            date_posted=parse_date(job.get("first_published") or job.get("updated_at")),
            # Greenhouse sends HTML that has been escaped once more
            description_html=html.unescape(job.get("content") or ""),
        )
        for job in data["jobs"]
    ]


def fetch_lever(company, board):
    jobs = []
    for job in get_json(f"https://api.lever.co/v0/postings/{board}", mode="json"):
        categories = job.get("categories") or {}
        locations = categories.get("allLocations") or [categories.get("location") or ""]
        # The requirements, where skills are named, are kept apart in "lists"
        sections = [job.get("description") or ""]
        sections += [f"<p>{s['text']}</p>{s['content']}" for s in job.get("lists") or []]
        created = job.get("createdAt")  # milliseconds since 1970
        jobs.append(make_job(
            "lever", board, job["id"], company, job["text"],
            location="; ".join(locations),
            url=job["hostedUrl"],
            date_posted=datetime.fromtimestamp(created / 1000, timezone.utc).replace(tzinfo=None) if created else None,
            description_html="".join(sections),
        ))
    return jobs


def fetch_ashby(company, board):
    data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    jobs = []
    for job in data["jobs"]:
        if not job.get("isListed", True):
            continue
        locations = [job.get("location") or ""]
        locations += [other["location"] for other in job.get("secondaryLocations") or []]
        jobs.append(make_job(
            "ashby", board, job["jobUrl"].rstrip("/").split("/")[-1], company, job["title"],
            location="; ".join(locations),
            url=job["jobUrl"],
            date_posted=parse_date(job.get("publishedAt")),
            description_html=job.get("descriptionHtml") or "",
        ))
    return jobs


FEEDS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}


# ---------- what the rest of the app calls ----------

def load_companies():
    return json.loads((HERE / "companies.json").read_text(encoding="utf-8"))


def fetch_company(entry):
    """All open jobs at one company, or None if its feed could not be read."""
    try:
        return FEEDS[entry["feed"]](entry["company"], entry["board"])
    except (requests.RequestException, ValueError, KeyError) as error:
        log.warning("Could not read the feed for %s: %r", entry["company"], error)
        return None


def newest_matches(jobs, query, location, results_wanted):
    matches = [
        job for job in jobs
        if title_matches(job["title"], query) and location_matches(job["location"], location)
    ]
    matches.sort(key=lambda job: job["date_posted"] or datetime.min, reverse=True)
    return [add_details(job) for job in matches[:results_wanted]]


def scrape(query, location, results_wanted=50, hours_old=None):
    """Search every company's feed. Returns (matching jobs, names of companies that failed)."""
    companies = load_companies()
    # Most of this time is spent waiting for replies, so wait for several at once
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch_company, companies))

    failed = [entry["company"] for entry, jobs in zip(companies, results) if jobs is None]
    jobs = [job for company_jobs in results if company_jobs for job in company_jobs]

    if hours_old:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=hours_old)
        jobs = [job for job in jobs if job["date_posted"] and job["date_posted"] >= cutoff]

    return newest_matches(jobs, query, location, results_wanted), failed


def load_mock_jobs(query, location, results_wanted=50):
    """Made-up jobs, used only when no real feed can be reached."""
    rows = json.loads((HERE / "mock_jobs.json").read_text(encoding="utf-8"))
    jobs = [
        make_job(
            "mock", "sample", row["id"], row["company"], row["title"], row["location"],
            url="", date_posted=None, description_html=row["description"],
        )
        for row in rows
    ]
    return newest_matches(jobs, query, location, results_wanted)
