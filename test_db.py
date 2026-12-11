
import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from config import get_settings


async def test_connection():
    engine = create_async_engine(
        get_settings().get_database_url(),
        pool_pre_ping=True
    )

    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT current_database(), current_user")
            )

            print("Database connection successful!")
            print("Database and user:", result.fetchone())

    except Exception as error:
        print("Database connection failed!")
        print(type(error).__name__, str(error))

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(test_connection())
