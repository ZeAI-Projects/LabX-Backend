# API structure

The folder layout follows the supplied template in [code-standards/python.md](../code-standards/python.md).
The `api_1` and `api_2` names in that template are represented by the existing feature names:

```text
LabX-Backend/
  main.py
  .env
  requirements.txt
  config.py
  database/
    __init__.py
    database.py
  src/
    controller/
      profiles_controller.py
      passports_controller.py
      leaderboard_controller.py
      filters_controller.py
    service/
      profile_service.py
      passport_service.py
      leaderboard_service.py
      filter_service.py
    repository/
      profile_repository.py
      passport_repository.py
      leaderboard_repository.py
      filter_repository.py
    utils/
      profile_utils.py
      passport_utils.py
      filter_utils.py
    validators/
      validator.py
    models/
    routes/
      routes.py
  migrations/
  tests/
```

The tree shows the feature modules and the supporting folders. Shared helpers and legacy API modules also
remain in the corresponding layers. `models/` holds database and response models; `routes/` holds endpoint
registration. The six API endpoints retain their existing URLs and remain separate operations.

Import database definitions from `database.database` and controllers from `src.controller`.

`main.py` initializes the app, registers routes and shared exception handlers, and configures middleware.
`src/routes/routes.py` declares every route, including its HTTP method, authentication/session dependencies,
request/response documentation and response model. The five existing unversioned routes are registered
there alongside the six versioned feature operations.

Controllers handle HTTP input and response envelopes. Services coordinate business rules, repository calls,
transactions and storage. Repositories take an explicit `AsyncSession` and perform database operations.
These layers use module-level functions. Controller files live under the singular `src/controller/` folder.

| API | Controller module | Service function | Repository modules |
| --- | --- | --- | --- |
| `GET /api/v1/profiles` | `profiles_controller.py` | `profile_service.get_profile` | `profile_repository`, `founder_repository` |
| `PUT /api/v1/profiles` | `profiles_controller.py` | `profile_service.update_profile` | `profile_repository`, `founder_repository` |
| `GET /api/v1/founder-passport` | `passports_controller.py` | `passport_service.get_founder_passport` | `passport_repository`, `founder_repository` |
| `POST /api/v1/founder-passport` | `passports_controller.py` | `passport_service.save_founder_passport` | `passport_repository`, `founder_repository` |
| `GET /api/v1/leaderboard` | `leaderboard_controller.py` | `leaderboard_service.get_leaderboard` | `leaderboard_repository` |
| `GET /api/v1/filter` | `filters_controller.py` | `filter_service.get_filter_options` | `filter_repository`, `founder_repository` |

Request and response models remain separate from database models in `src/models/`. Validation functions
for all features live in `src/validators/validator.py`, including domain uniqueness, scalar query checks,
safe Pydantic error messages, and file size, MIME and signature checks. Input field constraints remain
on the corresponding Pydantic request models.
Filter query parsing and Pydantic validation run inside the controller handler.
The Filter route uses `Depends(...)` defaults and calls its imported controller with
named arguments, following the authentication branch's
[route structure](https://github.com/ZeAI-Projects/LabX-Backend/blob/7d73039822208cd47cee3510f56675f18d83dfbb/src/routes/routes.py)
and [controller structure](https://github.com/ZeAI-Projects/LabX-Backend/blob/7d73039822208cd47cee3510f56675f18d83dfbb/src/controllers/auth_controller.py).
Its optional `user_uuid` enables roadmap lookup; without it, roadmap-derived lists
are empty. The service reads the complete active domain catalog once, validates
selected domain IDs against it, and reuses it across the response groups.
`PreparedUpload` is a value object in `models/upload_model.py`.

Utilities provide bounded JSON/multipart parsing, feature response mapping, workflow metadata, filter
choice labels, error envelopes and OpenAPI generation. The storage client retains per-operation upload
state so failed transactions can delete only their newly uploaded objects. Services instantiate that client
for each operation; there is no shared mutable service instance.

Leaderboard and Filter share one route error boundary in `utils/route_utils.py`. It catches unexpected
failures inside response middleware so browser clients retain CORS headers. Expected validation and access
failures use the centralized handlers in `utils/api_errors.py`; controllers contain no route classes.

The HTTP contracts are preserved: Profile and Passport use numeric statuses, while Leaderboard and Filter
use string statuses and structured errors. Passport draft saves return 200 and submissions return 202.
Postman URLs and bodies remain the same. Authentication, private-profile redaction, evidence ownership,
upload limits, transaction locks and ranking rules remain in their respective layers.

Existing unit tests mock repository functions. API tests exercise the real routes and services with isolated
databases and mocked external services. Optional PostgreSQL tests require a dedicated `labx_test_*` database;
they must never use the configured application database.
