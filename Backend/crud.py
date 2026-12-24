from models import Job
from scraper import location_terms
from sqlalchemy import func, or_
from sqlalchemy.orm import Session


def save_job(db: Session, job_data):
    """Add a job, or update it if we already have it. Returns True if it was new."""
    fields = {**job_data, "tags": ",".join(job_data["tags"])}
    job = db.query(Job).filter(Job.job_id == fields["job_id"]).first()
    is_new = job is None
    if is_new:
        job = Job()
        db.add(job)
    for name, value in fields.items():
        setattr(job, name, value)
    return is_new


def delete_mock_jobs(db: Session):
    db.query(Job).filter(Job.source == "mock").delete()


def query_jobs(db: Session, limit=50, offset=0, skill=None, q=None, location=None):
    query = db.query(Job)
    if skill:
        # Tags are stored as "Java,SQL". The added commas make "java" match
        # the whole tag, so it does not also find "JavaScript".
        tags = func.lower("," + Job.tags + ",")
        query = query.filter(tags.contains(f",{skill.strip().lower()},", autoescape=True))
    for word in (q or "").split():
        query = query.filter(Job.title.icontains(word, autoescape=True))
    terms = location_terms(location)
    if terms:
        query = query.filter(or_(*[Job.location.icontains(term, autoescape=True) for term in terms]))
    return query.order_by(Job.date_posted.desc(), Job.id).offset(offset).limit(limit).all()
