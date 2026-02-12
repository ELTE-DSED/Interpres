import logging
import os

# Force HuggingFace cache to a writable location (override external drive)
os.environ["HF_HOME"] = os.path.expanduser("~/.cache/huggingface")
os.environ["TRANSFORMERS_CACHE"] = os.path.expanduser("~/.cache/huggingface")
os.environ["HF_DATASETS_CACHE"] = os.path.expanduser("~/.cache/huggingface/datasets")

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s: %(message)s")

from dotenv import load_dotenv  # noqa: E402

load_dotenv()  # Load .env file

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from starlette.middleware.sessions import SessionMiddleware  # noqa: E402

from routes import router  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    from db.collections import seed_global_collections

    try:
        seed_global_collections()
    except Exception as e:
        print(f"Warning: Could not seed global collections: {e}")

    yield

    # Shutdown (nothing needed for now)


app = FastAPI(title="Interpres API", lifespan=lifespan)

# Session middleware for OAuth
app.add_middleware(
    SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "your-session-secret-change-in-production")
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include router
app.include_router(router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.backend.main:app", host="0.0.0.0", port=8001, reload=True)
