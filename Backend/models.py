import os
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Index
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///jobs.db")
# This setting only exists for SQLite; other databases reject it
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, unique=True, index=True)  # dedup key
    source = Column(String, index=True)  # greenhouse, lever, ashby, or mock
    title = Column(String, index=True)
    company = Column(String, index=True)
    location = Column(String, index=True)
    date_posted = Column(DateTime)
    description = Column(Text)
    url = Column(String)
    tags = Column(String)  # CSV list of tags/skills

    __table_args__ = (
        Index("ix_title_company", "title", "company"),
    )

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db_session():
    return SessionLocal()
