"""Run the local development API as one named Postman test account.

Examples (separate terminals):
    python -m scripts.run_postman_account --account sriram --port 8080
    python -m scripts.run_postman_account --account deshikh --port 8082

Uses the configured database and storage. Profile edits change the selected real
test account. Authentication is disabled only in this loopback-bound process;
the .env file is not changed. This does not test Supabase sign-in.
"""

import argparse
import asyncio
import os
from uuid import UUID

import uvicorn
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from config import get_settings

ACCOUNTS = {
    "sriram": UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa"),
    "deshikh": UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded"),
}


async def account_email(account_id: UUID) -> str:
    """Look up the matching email without writing to the database."""
    engine = create_async_engine(
        get_settings().database_url,
        hide_parameters=True,
        connect_args={
            "timeout": 10,
            "server_settings": {"default_transaction_read_only": "on", "statement_timeout": "15000"},
        },
    )
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT email FROM users WHERE id = :id AND is_active AND role = 'FOUNDER'"),
                {"id": account_id},
            )
            email = result.scalar_one_or_none()
            if not email:
                raise ValueError("The selected test account must be an active founder with an email.")
            return email
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", choices=tuple(ACCOUNTS), required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        email = asyncio.run(account_email(ACCOUNTS[args.account]))
    except Exception as exc:
        # Database connection details and credentials must not appear in output.
        parser.exit(1, f"Cannot load the test account ({type(exc).__name__}). Check local database settings.\n")
    os.environ.update({
        "APP_ENV": "development",
        "AUTH_ENABLED": "false",
        "DEV_USER_ID": str(ACCOUNTS[args.account]),
        "DEV_USER_EMAIL": email,
    })
    get_settings.cache_clear()
    print(f"Local Postman caller: {args.account}; http://127.0.0.1:{args.port}; No Auth", flush=True)
    uvicorn.run("main:app", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
