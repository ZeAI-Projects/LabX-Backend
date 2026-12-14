# Test GET Profile without real inactive or mentor accounts

Run this separate, local-only server from the `LabX-Backend` directory:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_profile_test_server
```

It uses an in-memory SQLite database with three sample accounts. It does not read or modify the
configured application database and exposes no profile-edit or Passport routes. No `.env` changes
are required. The existing app can continue running on port 8080.

Use **GET**, **No Auth**, and an empty body in Postman. The test-server base URL is
`http://127.0.0.1:8081/api/v1/profiles`.

| Query | Expected result |
| --- | --- |
| No parameters | 200, active sample founder, SELF |
| `profile_id=10000000-0000-4000-8000-000000000001` | 200, public sample founder, OTHER |
| `profile_id=10000000-0000-4000-8000-000000000002` | 403, inactive founder |
| `profile_id=10000000-0000-4000-8000-000000000003` | 403, mentor |

The 403 response includes `An active founder account is required.` These requests run the real
Profile controller, business rules, repository and SQL queries against temporary data. They do
not test production authentication, PostgreSQL-specific behavior, or real account data.

To test an inactive or mentor **caller**, stop this server with Ctrl+C, then select a caller:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_profile_test_server --caller inactive
# Or:
.\.venv\Scripts\python.exe -m scripts.run_profile_test_server --caller mentor
```

GET `/api/v1/profiles` without query parameters must then return 403. The caller is selected at
startup; headers and query parameters cannot change its identity or role.

Stop with Ctrl+C when finished. All sample records disappear. For your real development database,
use your regular server on port 8080 again. Record these cases as tests against **isolated sample data**.
