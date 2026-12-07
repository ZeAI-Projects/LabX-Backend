import os


from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

_DATABASE_VARIABLES = ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME")
_missing_variables = [name for name in _DATABASE_VARIABLES if not os.getenv(name)]
if _missing_variables:
    raise RuntimeError(
        "Missing required database environment variables: "
        + ", ".join(_missing_variables)
    )

try:
    _database_port = int(os.environ["DB_PORT"])
except ValueError as error:
    raise RuntimeError("DB_PORT must be an integer.") from error
if not 1 <= _database_port <= 65535:
    raise RuntimeError("DB_PORT must be between 1 and 65535.")

_connect_args: dict[str, int | str] = {"connect_timeout": 10}
if os.getenv("DB_SSLMODE"):
    _connect_args["sslmode"] = os.environ["DB_SSLMODE"]

database_url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host=os.environ["DB_HOST"],
    port=_database_port,
    database=os.environ["DB_NAME"],
)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    connect_args=_connect_args,
)

session_local = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

base = declarative_base()


def get_database():
    """Yield a database session and always close it after the request."""
    database = session_local()

    try:
        yield database
    finally:
        database.close()