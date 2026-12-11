from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    service = request.app.state.model_service
    details = service.health()
    status = 200 if details["ready"] else 503
    return JSONResponse(status_code=status, content=details)
