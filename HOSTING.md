# Hosting: Local vs. Production

This document outlines the architectural and configuration differences when running Interpres in a local development environment versus deploying it to a production environment (such as Railway or Vercel).

## 1. Vector Database (LanceDB)

Interpres uses LanceDB to store document embeddings for RAG retrieval. The location of these embeddings changes based on the environment.

### Local Development
- **Storage:** Stored locally on the filesystem within the Docker container (or mounted via Docker volumes).
- **Configuration:** 
  - `LANCEDB_PATH=/lancedb` (or a local directory path).
  - In `docker-compose.yml`, you must ensure the `lancedb_data` volume is uncommented and mounted to persist vectors across container restarts.

### Production
- **Storage:** Hosted on Google Cloud Storage (GCS) for centralized remote access.
- **Configuration:** 
  - `LANCEDB_PATH=gs://<your-gcs-bucket-name>`
  - Authentication requires a valid Google Cloud Service Account. You must provide the `GOOGLE_APPLICATION_CREDENTIALS_JSON` environment variable containing the service account JSON string. 
  - *Note:* The backend automatically parses this JSON string into a temporary file on startup because the LanceDB Rust core underlying the Python library requires a physical file path for GCS authentication.

## 2. Image and File Storage

Transcribed manuscript images need to be stored and served to the frontend.

### Local Development
- **Storage:** Saved directly to the local filesystem.
- **Configuration:**
  - `UPLOADS_PATH=/uploads`
  - In `docker-compose.yml`, the `uploads_data` volume is mounted so that the backend can write to it, and Next.js can read/proxy from it.
  - Image URLs are stored as relative paths (e.g., `user_123_uuid.jpg`) in the Postgres database.

### Production
- **Storage:** Hosted on Vercel Blob storage.
- **Configuration:**
  - You must provide the `BLOB_READ_WRITE_TOKEN` environment variable.
  - When the backend detects an active Vercel Blob token, it bypasses the local filesystem and uploads images directly to the cloud.
  - Image URLs are stored as absolute URLs (e.g., `https://<hash>.public.blob.vercel-storage.com/...`) in the Postgres database.
  - To display these images, the frontend's `next.config.ts` must allow the Vercel Blob hostname in its `remotePatterns`.

## 3. URLs and Routing

### Local Development
- **Frontend URL:** `http://localhost:3000`
- **Backend API URL:** `http://localhost:8000`
- API Fetching (`NEXT_PUBLIC_API_URL`): Points to `http://localhost:8000`.

### Production
- **Frontend URL:** The domain assigned by your host (e.g., `https://interpres.vercel.app`).
- **Backend API URL:** The domain assigned by your host (e.g., `https://interpres-production.up.railway.app`).
- **Internal Server Fetching:** For Next.js Server Components, you must configure `INTERNAL_API_URL` (or rely on `NEXT_PUBLIC_API_URL`) to point to the live backend URL so that server-to-server data fetching works without CORS restrictions.

## 4. Environment Variables Checklist

When moving from local to production, ensure the following variables are updated:

| Variable | Local Example | Production Example |
| -------- | ------------- | ------------------ |
| `DATABASE_URL` | `postgresql://user:pass@postgres:5432/db` | `postgresql://railway-user:pass@db.railway.app...` |
| `LANCEDB_PATH` | `/lancedb` | `gs://interpres-lancedb-bucket` |
| `GOOGLE_APPLICATION_CREDENTIALS_JSON` | *(Not required)* | `{ "type": "service_account", ... }` |
| `BLOB_READ_WRITE_TOKEN` | *(Not required)* | `vercel_blob_rw_...` |
| `FRONTEND_URL` | `http://localhost:3000` | `https://your-frontend-domain.com` |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | `https://your-backend-domain.com` |
| `SESSION_SECRET` | `local-dev-secret` | `secure-random-64-char-string` |
| `JWT_SECRET_KEY` | `local-jwt-secret` | `secure-random-128-char-string` |
| `ENCRYPTION_KEY` | *(Fernet generated key)* | *(Must be the SAME Fernet key used to encrypt existing API tokens)* |
