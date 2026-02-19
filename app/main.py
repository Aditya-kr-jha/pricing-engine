from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import get_settings
from app.db.models import Base
from app.db.session import create_async_engine_and_sessionmaker
from app.services.competition_service import CompetitionService
from app.services.forecast_service import ForecastService
from app.services.optimizer_service import OptimizerService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    settings.shap_dir.mkdir(parents=True, exist_ok=True)
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    engine, session_maker = create_async_engine_and_sessionmaker(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_maker = session_maker

    forecast_service = ForecastService(settings=settings)
    competition_service = CompetitionService(default_match_rate=0.6)
    app.state.forecast_service = forecast_service
    app.state.optimizer_service = OptimizerService(
        forecast_service=forecast_service,
        competition_service=competition_service,
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield
    await engine.dispose()


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(api_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

