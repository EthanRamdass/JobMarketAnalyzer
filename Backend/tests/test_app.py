"""These tests never touch the network: get_json is replaced with saved replies."""
from datetime import datetime

import pytest
import requests

import scraper
from app import app
from models import Base, engine

COMPANIES = [
    {"company": "Alpha", "feed": "greenhouse", "board": "alpha"},
    {"company": "Beta", "feed": "lever", "board": "beta"},
    {"company": "Gamma", "feed": "ashby", "board": "gamma"},
]

REPLIES = {
    "greenhouse": {"jobs": [
        {"id": 1, "title": "Software Engineer Intern", "location": {"name": "New York, NY"},
         "absolute_url": "https://example.com/1", "first_published": "2026-12-01T10:00:00-05:00",
         "content": "&lt;p&gt;Write &lt;b&gt;Java&lt;/b&gt; and SQL&lt;/p&gt;"},
        {"id": 2, "title": "Internal Software Engineer", "location": {"name": "Chicago"},
         "absolute_url": "https://example.com/2", "updated_at": "2026-12-02T10:00:00Z", "content": ""},
    ]},
    "lever": [
        {"id": "b1", "text": "Software Engineering Internship", "hostedUrl": "https://example.com/b1",
         "categories": {"location": "London", "allLocations": ["London", "NYC"]},
         "createdAt": 1764633600000, "description": "<div>Join us.</div>",
         "lists": [{"text": "Requirements", "content": "<li>JavaScript</li><li>C++</li>"}]},
    ],
    "ashby": {"jobs": [
        {"title": "Software Engineer", "location": "Remote", "isListed": True,
         "secondaryLocations": [{"location": "New York"}], "publishedAt": "2026-12-05T16:21:55.393+00:00",
         "jobUrl": "https://jobs.ashbyhq.com/gamma/abc", "descriptionHtml": "<p>Python</p>"},
        {"title": "Software Engineer", "location": "New York", "isListed": False,
         "jobUrl": "https://jobs.ashbyhq.com/gamma/hidden", "descriptionHtml": ""},
    ]},
}


def fake_get_json(url, **params):
    return REPLIES[next(name for name in REPLIES if name in url)]


def broken_get_json(url, **params):
    raise requests.ConnectionError("no network")


@pytest.fixture
def client(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(scraper, "load_companies", lambda: COMPANIES)
    monkeypatch.setattr("store.load_companies", lambda: COMPANIES)
    monkeypatch.setattr(scraper, "get_json", fake_get_json)
    return app.test_client()


def scrape(client, **body):
    return client.post("/api/scrape", json=body).get_json()


def test_all_three_feeds_are_saved_in_one_shape(client):
    result = scrape(client, query="Software Engineer", location="New York, NY")
    assert (result["source"], result["found"], result["inserted"]) == ("live", 3, 3)
    jobs = client.get("/api/jobs").get_json()
    assert [job["company"] for job in jobs] == ["Gamma", "Alpha", "Beta"]  # newest first
    assert jobs[1]["description"] == "Write Java and SQL"
    assert jobs[1]["tags"] == ["Java", "SQL"]
    assert jobs[1]["date_posted"] == "2026-12-01T15:00:00"  # converted to UTC
    assert jobs[2]["tags"] == ["JavaScript", "C++"]
    assert not any(job["is_mock"] for job in jobs)


def test_scraping_twice_does_not_make_duplicates(client):
    scrape(client)
    again = scrape(client)
    assert (again["inserted"], again["updated"]) == (0, 3)
    assert len(client.get("/api/jobs").get_json()) == 3


def test_skill_filter_matches_the_whole_skill(client):
    scrape(client)
    jobs = client.get("/api/jobs?skill=java").get_json()
    assert [job["company"] for job in jobs] == ["Alpha"]


def test_one_failed_company_does_not_stop_the_others(client, monkeypatch):
    def one_broken(url, **params):
        return broken_get_json(url) if "lever" in url else fake_get_json(url)
    monkeypatch.setattr(scraper, "get_json", one_broken)
    result = scrape(client)
    assert (result["source"], result["found"], result["failed_companies"]) == ("live", 2, ["Beta"])


def test_mock_jobs_are_labelled_and_removed_once_real_ones_arrive(client, monkeypatch):
    monkeypatch.setattr(scraper, "get_json", broken_get_json)
    assert scrape(client)["source"] == "mock"
    jobs = client.get("/api/jobs").get_json()
    assert jobs and all(job["is_mock"] for job in jobs)

    monkeypatch.setattr(scraper, "get_json", fake_get_json)
    scrape(client)
    assert not any(job["is_mock"] for job in client.get("/api/jobs").get_json())


def test_no_matches_is_not_replaced_with_mock_jobs(client):
    result = scrape(client, query="Astronaut")
    assert (result["source"], result["found"]) == ("live", 0)


def test_hours_old_leaves_out_older_jobs(client):
    hours = (datetime.now() - datetime(2026, 12, 4)).total_seconds() / 3600
    assert scrape(client, hours_old=hours)["found"] == 1


@pytest.mark.parametrize("title, query, expected", [
    ("Software Engineering Intern", "software engineer intern", True),
    ("Engineer, Software", "Software Engineer", True),
    ("Internal Tools Engineer", "intern", False),
    ("C++ Developer", "c++", True),
])
def test_title_matches(title, query, expected):
    assert scraper.title_matches(title, query) is expected
