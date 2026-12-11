import json
import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app, service  # noqa: E402


class PredictionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()
        schema = json.loads(
            (ROOT / "dataset/processed/feature_engineering/inference_schema.json").read_text(encoding="utf-8")
        )
        pipeline = service.preprocessing
        cls.features = {name: 0.0 for name in schema["numeric_features"]}
        for name, categories in zip(
            schema["categorical_features"], pipeline["categorical_encoder"].categories_
        ):
            cls.features[name] = str(categories[0]) if len(categories) else None

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)

    def test_model_loading_and_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ready"])
        self.assertEqual(set(data["available_models"]), {"random_forest", "decision_tree", "xgboost"})
        self.assertEqual(data["default_model"], "XGBoost V4 Group-Aware")
        self.assertEqual(service.v4_metadata["model"], "xgboost_model_v4_group_aware.joblib")
        self.assertEqual(service.model_paths["xgboost"].name, "xgboost_model_v4_group_aware.joblib")
        self.assertEqual(list(service.models["xgboost"].feature_names_in_), service.v4_config["feature_order"])
        self.assertEqual(len(service.v4_config["feature_order"]), 84)

    def test_valid_input_defaults_to_xgboost_v4(self):
        response = self.client.post("/predict", json={"features": self.features})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["model"], "xgboost")
        self.assertEqual(set(body), {"model", "prediction", "confidence", "confidence_percent", "comparisons"})
        self.assertIsNone(body["comparisons"])
        self.assertIn(body["prediction"], set(service.encoder.classes_))
        self.assertIsInstance(body["prediction"], str)
        self.assertGreaterEqual(body["confidence"], 0)
        self.assertLessEqual(body["confidence"], 1)

    def test_model_selection_and_comparison(self):
        response = self.client.post("/predict", json={"features": self.features, "model": "all"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["comparisons"]), {"random_forest", "decision_tree", "xgboost"})

    def test_v4_uses_exact_ordered_84_features_and_unseen_categories(self):
        unseen = dict(self.features)
        for name in service.v4_preprocessing["categorical_features"]:
            unseen[name] = f"__sentinelai_test_unseen__{name}__"
        matrix = service.preprocess_v4(unseen)
        expected = service.v4_config["feature_order"]
        self.assertEqual(list(matrix.columns), expected)
        self.assertEqual(matrix.shape, (1, 84))
        self.assertTrue({"Flow ID", "Src IP", "Dst IP", "Timestamp"}.isdisjoint(matrix.columns))
        import pandas as pd

        categorical_names = service.v4_preprocessing["categorical_features"]
        cat_frame = pd.DataFrame([[unseen[name] for name in categorical_names]], columns=categorical_names)
        cat_filled = service.v4_preprocessing["legacy_preprocessing_pipeline"]["categorical_imputer"].transform(
            cat_frame
        )
        cat_filled = pd.DataFrame(cat_filled, columns=categorical_names)
        cat_codes = service.v4_preprocessing["v4_categorical_encoder"].transform(cat_filled)
        self.assertTrue((cat_codes == -1).all())
        response = self.client.post("/predict", json={"features": unseen, "model": "xgboost"})
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json()["prediction"], set(service.encoder.classes_))

    def test_invalid_categorical_value_is_rejected(self):
        malformed = dict(self.features)
        name = service.v4_preprocessing["categorical_features"][0]
        malformed[name] = 123
        response = self.client.post("/predict", json={"features": malformed})
        self.assertEqual(response.status_code, 422)

    def test_missing_feature_is_rejected(self):
        incomplete = dict(self.features)
        incomplete.pop(next(iter(incomplete)))
        response = self.client.post("/predict", json={"features": incomplete})
        self.assertEqual(response.status_code, 422)
        self.assertIn("Missing required feature", response.json()["detail"])

    def test_invalid_numeric_value_is_rejected(self):
        malformed = dict(self.features)
        numeric_name = next(iter(service.schema["numeric_features"]))
        malformed[numeric_name] = "not-a-number"
        response = self.client.post("/predict", json={"features": malformed})
        self.assertEqual(response.status_code, 422)

    def test_missing_and_non_finite_values_use_training_imputation(self):
        nullable = dict(self.features)
        nullable[service.schema["numeric_features"][0]] = None
        nullable[service.schema["numeric_features"][1]] = "Infinity"
        nullable[service.schema["categorical_features"][0]] = None
        response = self.client.post("/predict", json={"features": nullable})
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
