import logging
import os

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s: %(message)s")

from dotenv import load_dotenv  # noqa: E402

load_dotenv()  # Load .env file

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from src.backend.routes import router  # noqa: E402
from starlette.middleware.sessions import SessionMiddleware  # noqa: E402
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup Database Connections
    from src.backend.db.collections import seed_global_collections

    try:
        seed_global_collections()
    except Exception as e:
        logging.warning(f"Could not seed global collections: {e}")

    yield

    # Shutdown (nothing needed for now)


app = FastAPI(title="Interpres API", lifespan=lifespan)

# Trust Railway's reverse proxy headers (fixes https:// in url_for behind proxy)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

# Session middleware for OAuth
app.add_middleware(
    SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "your-session-secret-change-in-production")
)

# Configure CORS
frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
origins = ["http://localhost:3000", "http://127.0.0.1:3000"]

# Add FRONTEND_URL to origins if it exists and isn't already there
if frontend_url and frontend_url not in origins:
    # Handle comma-separated list if multiple URLs are provided
    if "," in frontend_url:
        origins.extend([url.strip() for url in frontend_url.split(",")])
    else:
        origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include router
app.include_router(router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.backend.main:app", host="0.0.0.0", port=8001, reload=True)
