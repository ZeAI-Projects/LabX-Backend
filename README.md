# LabX Backend

FastAPI backend for LabX achievements, chat suggestions, and Chats.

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

`DATABASE_URL` is used by the async SQLAlchemy engine. A plain
`postgresql://` URL is routed through the declared `asyncpg` driver; URLs with
an explicit driver are preserved. The configured server key is not returned
to API clients.

Chat operations temporarily use the mock user ID in the controller while
authentication is being integrated. Callers do not provide a user ID. The
mock user must exist and be active; Chat access is scoped by
`chat_sessions.user_id`. Suggestions are global and are not filtered by user.

## Run locally

Start the application from the repository root:

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8080
```

The interactive OpenAPI page is available at `http://localhost:8080/docs`.

## API

Existing endpoints:

- `GET /api/v1/` and `GET /api/v1/health`
- `GET /api/v1/achievements`
- `GET /api/v1/suggestions`
- `GET /api/v1/chats`
- `POST /api/v1/chats`
- `GET /api/v1/chats/{chat_id}`
- `PATCH /api/v1/chats/{chat_id}`
- `DELETE /api/v1/chats/{chat_id}`

Chat operations validate the active mock user and scope access to that user's
Chats. Suggestions return up to four random active records. Deleting a Chat is
a soft delete.

Chat write request example:

```json
{
  "chat_type": "new_chat",
  "chat_name": "Planning",
  "description": null,
  "roadmap_uuid": null,
  "chat_conversation": [
    {
      "order": 1,
      "role": "user",
      "chat_message": "Help me plan",
      "timestamp": "2026-12-09T10:00:00Z"
    }
  ]
}
```

`suggested_chat` uses the same fields but requires `chat_name`. The `existing`
variant uses `chat_type: "existing"`, `chat_uuid`, `chat_name`, and
the complete `chat_conversation`. Its optional `roadmap_uuid` can be set to an
owned active Roadmap or `null` to clear the association; omitting it preserves
the current association. PATCH uses `{"chat_name": "<new-name>"}`.

## Manual API verification

Use the interactive API documentation at `http://localhost:8080/docs` or send
requests to the endpoints listed above. Use only a local or dedicated test
database for write and soft-delete requests.

The backend has no automated test suite. API behavior should be verified
manually against the existing request and response schemas; no database
migrations are run by the application startup command.
