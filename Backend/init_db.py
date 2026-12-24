"""Create an empty database. Any saved jobs are cleared; scraping brings them back."""
from models import Base, engine, init_db

if __name__ == "__main__":
    print("Initializing database...")
    Base.metadata.drop_all(bind=engine)
    init_db()
    print("Database initialized successfully!")
