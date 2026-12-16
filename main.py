
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from database import dispose_database_engine
from src.exception_handlers import register_exception_handlers
from src.routes.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Dispose of the shared database engine when the application stops."""
    yield
    await dispose_database_engine()


app = FastAPI(lifespan=lifespan)
register_exception_handlers(app)
app.include_router(router)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
    )
