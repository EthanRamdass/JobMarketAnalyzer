"""Save scraped jobs in the database."""
import os

from sqlalchemy.orm import Session

from crud import delete_mock_jobs, save_job
from scraper import load_companies, load_mock_jobs, scrape


def fetch_and_store_jobs(db: Session, query="Software Engineer", location="New York, NY", results_wanted=50, hours_old=None):
    if os.getenv("USE_MOCK_DATA") == "1":
        jobs, failed, source = [], [], "mock"
    else:
        jobs, failed = scrape(query, location, results_wanted, hours_old)
        # A search that finds nothing is a real answer. Only fall back to the
        # made-up jobs when not one company's feed could be reached.
        source = "mock" if len(failed) == len(load_companies()) else "live"

    if source == "mock":
        jobs = load_mock_jobs(query, location, results_wanted)
    else:
        delete_mock_jobs(db)

    inserted = sum(save_job(db, job) for job in jobs)
    db.commit()
    return {
        "source": source,
        "found": len(jobs),
        "inserted": inserted,
        "updated": len(jobs) - inserted,
        "failed_companies": failed,
    }
