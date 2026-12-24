import os
import sys
from pathlib import Path

# Use a temporary in-memory database, never the real jobs.db
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["USE_MOCK_DATA"] = "0"
sys.path.insert(0, str(Path(__file__).parent.parent))
