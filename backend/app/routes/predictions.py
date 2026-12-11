from fastapi import APIRouter, HTTPException, Request

from backend.app.schemas.prediction import PredictionRequest, PredictionResponse

router = APIRouter(tags=["predictions"])


@router.post("/predict", response_model=PredictionResponse)
def predict(body: PredictionRequest, request: Request):
    service = request.app.state.model_service
    try:
        result = service.predict(body.features, body.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result
