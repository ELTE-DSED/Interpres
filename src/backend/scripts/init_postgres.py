import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv()

from db.base import DATABASE_URL, init_db  # noqa: E402

if __name__ == "__main__":
    print(f"Initializing Postgres Database with URL: {DATABASE_URL}")
    init_db()
    print("Done!")
