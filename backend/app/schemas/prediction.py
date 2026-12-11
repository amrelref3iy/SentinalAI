from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ModelName = Literal["random_forest", "decision_tree", "xgboost", "all"]


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    features: dict[str, Any] = Field(
        description="Raw network flow features, keyed by the exact feature names in the inference schema."
    )
    model: ModelName = "xgboost"


class SinglePrediction(BaseModel):
    prediction: str
    confidence: float = Field(ge=0, le=1, description="Maximum class probability, from 0 to 1.")
    confidence_percent: float = Field(ge=0, le=100)


class PredictionResponse(BaseModel):
    model: str
    prediction: str | None = None
    confidence: float | None = None
    confidence_percent: float | None = None
    comparisons: dict[str, SinglePrediction] | None = None
