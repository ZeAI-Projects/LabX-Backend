import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")

encoded_user = quote_plus(DB_USER)
encoded_password = quote_plus(DB_PASSWORD)

database_url = (
    f"postgresql://{encoded_user}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(
    database_url,
    pool_pre_ping=True
)

session_local = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

base = declarative_base()


def get_database():
    print("Creating a new database session...")
    print(f"Database URL: {database_url}")
    database = session_local()

    try:
        yield database
    finally:
        database.close()