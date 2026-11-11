"""FastAPI application entrypoint."""

from app.bootstrap import create_app
from app.config import settings

app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
