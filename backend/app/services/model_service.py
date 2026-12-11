import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACT_DIR = PROJECT_ROOT / "dataset" / "processed" / "feature_engineering"
MODEL_DIR = PROJECT_ROOT / "models"
V4_MODEL_NAME = "XGBoost V4 Group-Aware"
V4_MODEL_PATH = MODEL_DIR / "xgboost" / "xgboost_model_v4_group_aware.joblib"
V4_ENCODER_PATH = MODEL_DIR / "xgboost" / "label_encoder_v4_group_aware.joblib"
V4_PREPROCESSING_PATH = MODEL_DIR / "xgboost" / "preprocessing_pipeline_v4_group_aware.joblib"
V4_CONFIG_PATH = MODEL_DIR / "xgboost" / "xgboost_v4_group_aware_config.json"
V4_METADATA_PATH = MODEL_DIR / "xgboost" / "xgboost_v4_group_aware_metadata.json"

# Keep the existing public model identifiers. The xgboost identifier now points
# only to the V4 artifacts; the original XGBoost model is never loaded here.
MODEL_PATHS = {
    "random_forest": MODEL_DIR / "random_forest" / "random_forest_model.joblib",
    "decision_tree": MODEL_DIR / "decision_tree" / "decision_tree_model.joblib",
    "xgboost": V4_MODEL_PATH,
}


class ArtifactError(RuntimeError):
    pass


class ModelService:
    def __init__(self, artifact_dir: Path = ARTIFACT_DIR, model_paths=None):
        self.artifact_dir = Path(artifact_dir)
        self.model_paths = dict(MODEL_PATHS)
        if model_paths:
            self.model_paths.update(model_paths)
        # Do not permit an override to redirect the public xgboost key to V1/V2/V3.
        self.model_paths["xgboost"] = V4_MODEL_PATH
        self.models = {}
        self.encoder = None
        self.preprocessing = None
        self.v4_preprocessing = None
        self.v4_config = None
        self.v4_metadata = None
        self.schema = None
        self.load_error = None

    def load(self):
        try:
            schema_path = self.artifact_dir / "inference_schema.json"
            pipeline_path = self.artifact_dir / "preprocessing_pipeline.joblib"
            if not schema_path.is_file() or not pipeline_path.is_file():
                raise ArtifactError("Preprocessing schema or pipeline artifact is missing.")
            self.schema = json.loads(schema_path.read_text(encoding="utf-8"))
            self.preprocessing = joblib.load(pipeline_path)
            self._verify_legacy_pipeline()

            for name in ("random_forest", "decision_tree"):
                path = Path(self.model_paths[name])
                if not path.is_file():
                    raise ArtifactError(f"Model artifact is missing: {path}")
                model = joblib.load(path)
                if list(getattr(model, "feature_names_in_", [])) != self.schema["feature_columns"]:
                    raise ArtifactError(f"Feature order mismatch for {name} model.")
                self.models[name] = model

            v4_artifacts = [
                V4_MODEL_PATH,
                V4_ENCODER_PATH,
                V4_PREPROCESSING_PATH,
                V4_CONFIG_PATH,
                V4_METADATA_PATH,
            ]
            missing = [str(path) for path in v4_artifacts if not path.is_file()]
            if missing:
                raise ArtifactError(f"Required XGBoost V4 artifacts are missing: {missing}")
            self.v4_config = json.loads(V4_CONFIG_PATH.read_text(encoding="utf-8"))
            self.v4_metadata = json.loads(V4_METADATA_PATH.read_text(encoding="utf-8"))
            self.v4_preprocessing = joblib.load(V4_PREPROCESSING_PATH)
            v4_model = joblib.load(V4_MODEL_PATH)
            self.encoder = joblib.load(V4_ENCODER_PATH)
            self._verify_v4_artifacts(v4_model)
            self.models["xgboost"] = v4_model
            self.load_error = None
        except ArtifactError as exc:
            self.load_error = str(exc)
            raise
        except Exception as exc:
            self.load_error = f"Could not load model artifacts: {exc}"
            raise ArtifactError(self.load_error) from exc

    def _verify_legacy_pipeline(self):
        p = self.preprocessing
        if p["feature_columns"] != self.schema["feature_columns"]:
            raise ArtifactError("Pipeline feature order does not match inference schema.")
        if p["numeric_features"] != self.schema["numeric_features"]:
            raise ArtifactError("Pipeline numeric feature list does not match schema.")
        if p["categorical_features"] != self.schema["categorical_features"]:
            raise ArtifactError("Pipeline categorical feature list does not match schema.")

    def _verify_v4_artifacts(self, model):
        adapter = self.v4_preprocessing
        required_adapter_keys = {
            "legacy_preprocessing_pipeline",
            "legacy_categorical_encoder",
            "v4_categorical_encoder",
            "categorical_features",
            "numeric_features",
            "input_feature_order",
            "model_feature_order",
            "unknown_category_value",
        }
        if not isinstance(adapter, dict) or not required_adapter_keys.issubset(adapter):
            raise ArtifactError("XGBoost V4 preprocessing adapter has an unexpected structure.")

        expected_inputs = self.schema["feature_columns"]
        selected = self.v4_config.get("feature_order")
        excluded = {"Flow ID", "Src IP", "Dst IP", "Timestamp"}
        if adapter["input_feature_order"] != expected_inputs:
            raise ArtifactError("V4 adapter input feature order does not match inference schema.")
        if self.v4_config.get("all_input_features") != expected_inputs:
            raise ArtifactError("V4 configuration input features do not match inference schema.")
        if adapter["numeric_features"] != self.preprocessing["numeric_features"]:
            raise ArtifactError("V4 adapter numeric feature order does not match the saved preprocessing pipeline.")
        if adapter["categorical_features"] != self.preprocessing["categorical_features"]:
            raise ArtifactError("V4 adapter categorical features do not match the saved preprocessing pipeline.")
        if selected != adapter["model_feature_order"]:
            raise ArtifactError("V4 model feature order does not match the preprocessing adapter.")
        if selected != self.v4_metadata.get("selected_features"):
            raise ArtifactError("V4 model feature order does not match saved metadata.")
        if list(getattr(model, "feature_names_in_", [])) != selected:
            raise ArtifactError("Loaded V4 model feature names do not match saved configuration.")
        if len(selected) != 84 or getattr(model, "n_features_in_", None) != 84:
            raise ArtifactError("XGBoost V4 must expect exactly 84 model features.")
        if excluded.intersection(selected):
            raise ArtifactError("V4 model feature order contains a forbidden ID/time feature.")
        if set(selected) != set(adapter["numeric_features"]):
            raise ArtifactError("V4 selected features must match its saved numeric feature set.")
        if adapter["unknown_category_value"] != -1:
            raise ArtifactError("V4 adapter unknown-category behavior is not the expected -1 encoding.")
        if self.v4_config.get("selected_candidate") != self.v4_metadata.get("selected_candidate"):
            raise ArtifactError("V4 config and metadata identify different selected candidates.")
        if self.v4_metadata.get("model") != V4_MODEL_PATH.name:
            raise ArtifactError("V4 metadata points to a different model artifact.")
        if self.v4_metadata.get("encoder") != V4_ENCODER_PATH.name:
            raise ArtifactError("V4 metadata points to a different label encoder artifact.")
        if self.v4_metadata.get("preprocessing_adapter") != V4_PREPROCESSING_PATH.name:
            raise ArtifactError("V4 metadata points to a different preprocessing adapter.")
        if len(self.encoder.classes_) != 27:
            raise ArtifactError("V4 label encoder must contain all 27 trained classes.")
        if int(getattr(model, "n_classes_", 0)) != len(self.encoder.classes_):
            raise ArtifactError("V4 model class count does not match its label encoder.")
        if not np.array_equal(np.asarray(model.classes_), np.arange(len(self.encoder.classes_))):
            raise ArtifactError("V4 model class IDs do not match the label encoder's integer convention.")
        model_params = model.get_params()
        for name, expected_value in self.v4_config.get("hyperparameters", {}).items():
            if model_params.get(name) != expected_value:
                raise ArtifactError(f"V4 model parameter '{name}' does not match saved configuration.")

        v4_encoder = adapter["v4_categorical_encoder"]
        if getattr(v4_encoder, "handle_unknown", None) != "use_encoded_value" or getattr(
            v4_encoder, "unknown_value", None
        ) != -1:
            raise ArtifactError("V4 categorical encoder does not map unseen categories to -1.")

    def health(self):
        ready = bool(self.models and self.preprocessing and self.schema and not self.load_error)
        return {
            "status": "ok" if ready else "unavailable",
            "ready": ready,
            "default_model": V4_MODEL_NAME,
            "available_models": list(self.models),
            "error": self.load_error,
        }

    def _validate_features(self, features: dict[str, Any]):
        if not self.schema or not self.preprocessing:
            raise ArtifactError("Prediction service is not ready.")
        expected = self.schema["feature_columns"]
        missing = [name for name in expected if name not in features]
        extra = [name for name in features if name not in expected]
        if missing or extra:
            pieces = []
            if missing:
                pieces.append(f"Missing required feature fields: {missing}")
            if extra:
                pieces.append(f"Unexpected feature fields: {extra}")
            raise ValueError("; ".join(pieces))

    def preprocess(self, features: dict[str, Any]) -> pd.DataFrame:
        """Apply the original preprocessing once for the preserved RF/DT options."""
        self._validate_features(features)
        numeric_names = self.preprocessing["numeric_features"]
        categorical_names = self.preprocessing["categorical_features"]
        numeric, categorical = self._coerce_inputs(features, numeric_names, categorical_names)

        numeric_frame = pd.DataFrame([numeric], columns=numeric_names)
        categorical_frame = pd.DataFrame([categorical], columns=categorical_names)
        numeric_filled = pd.DataFrame(
            self.preprocessing["numeric_imputer"].transform(numeric_frame), columns=numeric_names
        )
        if categorical_names:
            cat_filled = pd.DataFrame(
                self.preprocessing["categorical_imputer"].transform(categorical_frame),
                columns=categorical_names,
            )
            # The legacy encoder was fitted without DataFrame feature names.
            cat_encoded = self.preprocessing["categorical_encoder"].transform(cat_filled.to_numpy())
            categorical_processed = pd.DataFrame(cat_encoded, columns=categorical_names)
        else:
            categorical_processed = pd.DataFrame(index=[0])
        output = pd.concat([numeric_filled, categorical_processed], axis=1)
        return output[self.schema["feature_columns"]].astype(np.float32)

    def preprocess_v4(self, features: dict[str, Any]) -> pd.DataFrame:
        """Apply the saved V4 adapter and return only V4's ordered 84 model inputs."""
        self._validate_features(features)
        adapter = self.v4_preprocessing
        pipeline = adapter["legacy_preprocessing_pipeline"]
        numeric_names = adapter["numeric_features"]
        categorical_names = adapter["categorical_features"]
        numeric, categorical = self._coerce_inputs(features, numeric_names, categorical_names)

        numeric_frame = pd.DataFrame([numeric], columns=numeric_names)
        categorical_frame = pd.DataFrame([categorical], columns=categorical_names)
        numeric_filled = pd.DataFrame(
            pipeline["numeric_imputer"].transform(numeric_frame), columns=numeric_names
        )
        cat_filled = pd.DataFrame(
            pipeline["categorical_imputer"].transform(categorical_frame), columns=categorical_names
        )
        cat_encoded = adapter["v4_categorical_encoder"].transform(cat_filled)
        categorical_processed = pd.DataFrame(cat_encoded, columns=categorical_names)
        processed_inputs = pd.concat([numeric_filled, categorical_processed], axis=1)
        ordered = processed_inputs[adapter["model_feature_order"]]
        if list(ordered.columns) != adapter["model_feature_order"]:
            raise ArtifactError("V4 preprocessing produced an unexpected model feature order.")
        return ordered.astype(np.float32)

    @staticmethod
    def _coerce_inputs(features, numeric_names, categorical_names):
        numeric = {}
        for name in numeric_names:
            value = features[name]
            if value is None:
                numeric[name] = np.nan
                continue
            if isinstance(value, bool):
                raise ValueError(f"Feature '{name}' must be numeric, not boolean.")
            try:
                numeric_value = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Feature '{name}' must be numeric or null.") from exc
            numeric[name] = numeric_value if math.isfinite(numeric_value) else np.nan

        categorical = {}
        for name in categorical_names:
            value = features[name]
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Feature '{name}' must be a string or null.")
            categorical[name] = np.nan if value is None else value
        return numeric, categorical

    def predict(self, features: dict[str, Any], requested_model: str):
        if not self.models:
            raise ArtifactError(self.load_error or "Prediction service is not ready.")
        names = list(self.models) if requested_model == "all" else [requested_model]
        unknown = [name for name in names if name not in self.models]
        if unknown:
            raise ValueError(f"Model is unavailable: {unknown[0]}")

        predictions = {}
        v4_matrix = self.preprocess_v4(features) if "xgboost" in names else None
        legacy_matrix = self.preprocess(features) if any(name != "xgboost" for name in names) else None
        for name in names:
            matrix = v4_matrix if name == "xgboost" else legacy_matrix
            predictions[name] = self._predict_one(name, matrix)
        if requested_model == "all":
            return {"model": "all", "comparisons": predictions}
        return {"model": requested_model, **predictions[requested_model]}

    def _predict_one(self, name, matrix):
        model = self.models[name]
        predicted = model.predict(matrix)[0]
        if name == "xgboost":
            predicted = self.encoder.inverse_transform(np.asarray([predicted], dtype=int))[0]
        probability = float(np.max(model.predict_proba(matrix)[0]))
        return {
            "prediction": str(predicted),
            "confidence": probability,
            "confidence_percent": probability * 100.0,
        }
