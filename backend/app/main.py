from fastapi import FastAPI

from app.api.v1 import api_v1_router
from app.api.v1.error_handlers import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(
        title="Testoria API",
        version="0.1.0",
        description="API для взаимодействия психологов и клиентов",
    )
    register_exception_handlers(app)
    app.include_router(api_v1_router)

    @app.get("/health", tags=["system"], summary="Проверка состояния сервиса")
    def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()