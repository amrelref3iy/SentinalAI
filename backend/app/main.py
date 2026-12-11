from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.app.routes.health import router as health_router
from backend.app.routes.predictions import router as predictions_router
from backend.app.services.model_service import ArtifactError, ModelService


service = ModelService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        service.load()
    except ArtifactError:
        # Keep the process available so /health can report a useful 503.
        pass
    app.state.model_service = service
    yield


app = FastAPI(title="SentinelAI V2 API", version="1.0.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(predictions_router)


@app.exception_handler(ArtifactError)
async def artifact_error_handler(request: Request, exc: ArtifactError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})
