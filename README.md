# LabX Backend

FastAPI backend for LabX achievements, chat suggestions, and Founder Chats.

## Architecture

The application follows a layered flow:

```text
Request → Controller → Service → Repository → Database
```

- `main.py` initializes FastAPI, registers routes, and configures exception handlers.
- `config.py` loads environment-backed settings.
- `database.py` creates the async SQLAlchemy engine and request-scoped sessions.
- `src/routes/` defines HTTP paths and request parameters.
- `src/controllers/` handles HTTP responses and expected API errors.
- `src/service/` owns business rules and transaction coordination.
- `src/repository/` contains parameterized database operations.
- `src/models/` contains Pydantic request and response schemas.
- `src/utils/` contains shared response and request helpers.

## Requirements and environment

Use Python 3.10 or later. Install the application dependencies with:

```powershell
python -m pip install -r requirements.txt
```

Configure these environment variables in a local `.env` file or the deployment
environment. Use real values only in a local secret store; never commit them.

```text
SUPABASE_URL=<your Supabase project URL>
SUPABASE_PUBLISHABLE_KEY=<your publishable key>
SUPABASE_SERVICE_ROLE_KEY=<optional server-side key>
SUPABASE_SECRET_KEY=<optional server-side storage key>
DATABASE_URL=<async PostgreSQL connection URL>
FRONTEND_ORIGINS=<optional comma-separated origins>
```

`DATABASE_URL` is used by the async SQLAlchemy engine. The configured server key
is not returned to API clients.

Founder-scoped Chat retrieval uses the required `founder_id` query parameter
on `GET /api/chats` and `GET /api/chats/{chatId}`. The UUID must belong to an
existing, active Founder. This parameter scopes retrieval; it is not an
authentication mechanism.

## Run locally

Start the application from the repository root:

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8080
```

The interactive OpenAPI page is available at `http://localhost:8080/docs`.

## API

Existing endpoints:

- `GET /` and `GET /health`
- `GET /achievements`
- `GET /api/suggestions`
- `GET /api/chats`
- `POST /api/chats`
- `GET /api/chats/{chatId}`
- `PATCH /api/chats/{chatId}`
- `DELETE /api/chats/{chatId}`

Chat write, rename, and delete operations use the existing active-Founder
ownership behavior. Chat writes and ownership-sensitive operations require
exactly one active Founder record. Suggestions are global and return up to four
active records. Deleting a Chat is a soft delete.

## Manual API verification

Use the interactive API documentation at `http://localhost:8080/docs` or send
requests to the endpoints listed above. Chat writes and ownership-sensitive
operations require exactly one active Founder record. Use only a local or
dedicated test database for write and soft-delete requests.

The backend has no automated test suite. API behavior should be verified
manually against the existing request and response schemas; no database
migrations are run by the application startup command.
