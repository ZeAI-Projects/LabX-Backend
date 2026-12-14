"""ASGI entry point: uvicorn main:app."""

import uvicorn

from config import get_settings
from src.application import create_app

app = create_app()

if __name__ == "__main__":
    host = "0.0.0.0" if get_settings().auth_enabled else "127.0.0.1"
    uvicorn.run("main:app", host=host, port=8080, reload=True)
