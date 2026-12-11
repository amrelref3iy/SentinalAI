# Network Traffic Detection (X-IDS)

X-IDS is an academic Network Intrusion Detection System project for classifying network-flow records with machine learning. It includes a React/Vite dashboard, a FastAPI inference service, CIC-IDS2017 preparation and evaluation notebooks, and a pre-trained XGBoost V4 Group-Aware model.

The current application analyzes uploaded CSV flows. It does not capture live packets, verify incidents, block traffic, record a durable event history, or run as a cloud service. Model predictions and confidence are informational outputs and need security-analyst context.

## Implemented features

- Upload or drag in a network-flow CSV, validate the expected feature headers, and submit each row to the prediction API.
- Show benign-versus-attack counts, predicted attack categories, per-row labels, and model confidence for the latest analysis.
- Search, filter, sort, paginate, and export the prediction results.
- Load the included normal and mixed-traffic sample CSVs from the local Vite development server.
- Check API health from the dashboard and show progress while records are analyzed.
- Use the collapsible sidebar, Projector Mode, and responsive/reduced-motion presentation settings.
- Use the backend's `/health` and `/predict` endpoints. The dashboard currently sends the `xgboost` model identifier for each flow.

The confidence value is the model's maximum class probability. It is not attack severity or a verified probability that an incident occurred.

## Planned capabilities

These pages are informational previews only. Each is marked **Coming Soon** in the dashboard; none of the listed capabilities is operational.

- **Detection Logging System:** searchable historical security-event records and investigation workflows.
- **Automated IPS Prevention:** validated policies for blocking or restricting traffic and raising alerts.
- **Live Cloud Deployment:** hosted frontend/API, secure remote API configuration, and deployment-health monitoring.

## Machine-learning model

The project classifies 27 CIC-IDS2017 labels, including BENIGN and multiple attack categories. The backend's default model is **XGBoost V4 Group-Aware**. Random Forest and Decision Tree artifacts are also loaded by the API and can be selected through the API contract; the dashboard itself currently calls XGBoost V4.

The upload/API schema contains 88 ordered input fields: 84 numeric features and four categorical/context fields (`Flow ID`, `Src IP`, `Dst IP`, and `Timestamp`). The V4 model uses an ordered set of 84 numeric features; the four context fields are not model inputs. The target `Label` is not required by the API and is removed by the frontend if present in an uploaded CSV. The saved preprocessing pipeline imputes missing values and encodes categorical inputs; unseen categorical values use the configured `-1` encoding.

Important inference artifacts are:

- `dataset/processed/feature_engineering/inference_schema.json`
- `dataset/processed/feature_engineering/preprocessing_pipeline.joblib`
- `models/xgboost/xgboost_model_v4_group_aware.joblib`
- `models/xgboost/label_encoder_v4_group_aware.joblib`
- `models/xgboost/preprocessing_pipeline_v4_group_aware.joblib`
- `models/xgboost/xgboost_v4_group_aware_config.json`
- `models/xgboost/xgboost_v4_group_aware_metadata.json`
- `models/random_forest/random_forest_model.joblib` and `models/decision_tree/decision_tree_model.joblib`

The backend also requires the inference schema and legacy preprocessing artifact above. It verifies the saved feature order and model artifacts when it starts.

### Reported evaluation

The saved V4 report evaluates 419,996 held-out CIC-IDS2017 rows. These are offline benchmark metrics from `models/evaluation/xgboost_v4_group_aware_final_comparison.csv`, not a promise of production performance.

| Metric | XGBoost V4 |
| --- | ---: |
| Accuracy | 0.999126 |
| Macro precision | 0.909816 |
| Macro recall | 0.876766 |
| Macro F1 | 0.886905 |
| Weighted F1 | 0.999113 |

The V4 candidate-selection workflow used a group-aware validation fold based on the source/destination IP, source/destination port, and protocol five-tuple. The saved test metrics still describe this dataset and evaluation split only. CIC-IDS2017 has an imbalanced class distribution and a limited capture environment; results may differ for rare classes, other networks, or shifted traffic. Review the per-class reports before interpreting aggregate scores.

## Dataset and preparation

The project uses the labeled CIC-IDS2017 flow dataset. The [Canadian Institute for Cybersecurity CIC-IDS2017 page](https://www.unb.ca/cic/datasets/ids-2017.html) provides the dataset downloads and citation information. Obtain its MachineLearningCSV data and extract the day CSVs under `dataset/raw/CIC-IDS2017/` before running the preparation notebooks.

Run the notebooks in order:

1. `01_Data_Inspection.ipynb` — inspect raw data and labels.
2. `02_Data_Cleaning.ipynb` — clean daily CSV files into `dataset/processed/`.
3. `03_EDA.ipynb` — examine class balance and feature distributions.
4. `04_Feature_Engineering.ipynb` — build the train/test data and saved preprocessing metadata.
5. `05_Model_Training.ipynb` — train and compare model versions, including the V4 workflow.
6. `06_Model_Evaluation.ipynb` — save evaluation reports and confusion matrices.
7. `07_Prediction_Testing.ipynb` — compare predictions with known test labels.

`dataset/raw/` is ignored and is not tracked. Generated `dataset/processed/*.csv` and `dataset/processed/feature_engineering/*_processed.csv.gz` files are also ignored for future untracked copies; the small schema, metadata, and inference preprocessing artifact remain required by the application.

**Current repository-history warning:** the current `main` commit already tracks six processed CSV files larger than 100 MB: the five `*_cleaned.csv` day files and `feature_engineering/train_processed.csv.gz`. `feature_engineering/test_processed.csv.gz` is also tracked and is below 100 MB. `.gitignore` does not remove tracked files or their historical Git blobs. This branch is not ready for a first push to a remote that does not already contain those blobs. See the GitHub safety audit in the handoff before pushing; local data has not been removed.

## Project structure

This tree reflects the current workspace. It omits `.git`, `.venv`, `node_modules`, build output, and Python cache directories. Dataset CSVs shown below are local/generated data, not application source.

```text
.
├── .gitignore
├── README.md
├── config.py
├── requirements.txt
├── backend/
│   ├── __init__.py
│   ├── requirements.txt
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── routes/
│       │   ├── __init__.py
│       │   ├── health.py
│       │   └── predictions.py
│       ├── schemas/
│       │   ├── __init__.py
│       │   └── prediction.py
│       └── services/
│           ├── __init__.py
│           └── model_service.py
├── dataset/
│   ├── raw/CIC-IDS2017/                  # local, ignored day CSVs
│   └── processed/
│       ├── friday_cleaned.csv
│       ├── monday_cleaned.csv
│       ├── thursday_cleaned.csv
│       ├── tuesday_cleaned.csv
│       ├── wednesday_cleaned.csv
│       └── feature_engineering/
│           ├── feature_metadata.json
│           ├── inference_schema.json
│           ├── preprocessing_pipeline.joblib
│           ├── test_processed.csv.gz
│           └── train_processed.csv.gz
├── docs/
│   ├── DASHBOARD_DESIGN_SYSTEM.md
│   ├── DASHBOARD_IMPLEMENTATION_REPORT.md
│   └── DEMO_RUNBOOK.md
├── frontend/
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── src/
│   │   ├── App.css
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   └── vite.config.js
├── models/
│   ├── decision_tree/decision_tree_model.joblib
│   ├── evaluation/                     # saved comparison and class reports
│   ├── prediction_results/
│   ├── random_forest/random_forest_model.joblib
│   ├── training_metadata.json
│   ├── training_results.csv
│   └── xgboost/                         # V1/V2/V3 and V4 artifacts/configs
├── notebooks/
│   ├── 01_Data_Inspection.ipynb
│   ├── 02_Data_Cleaning.ipynb
│   ├── 03_EDA.ipynb
│   ├── 04_Feature_Engineering.ipynb
│   ├── 05_Model_Training.ipynb
│   ├── 06_Model_Evaluation.ipynb
│   └── 07_Prediction_Testing.ipynb
├── src/                                 # legacy scaffold; files are currently empty
│   ├── evaluation/
│   ├── prediction/
│   ├── preprocessing/
│   └── training/
└── tests/
    ├── test_api.py
    ├── test_prediction.py
    ├── test_preprocessing.py
    └── test_data/
        ├── attack_test.csv
        └── normal_test.csv
```

## Technologies

- **Machine learning:** Python, pandas, NumPy, scikit-learn, XGBoost, joblib.
- **Backend:** FastAPI, Pydantic, Uvicorn.
- **Frontend:** React, Vite, JavaScript, CSS, SVG.
- **Testing:** Python `unittest`, FastAPI `TestClient`.
- **Research/development:** Jupyter Notebook, Matplotlib, Seaborn, Git, Windows PowerShell.

## Installation and setup (Windows PowerShell)

The configured local Git remote is `https://github.com/amrelref3iy/SentinalAI.git`. The clone command below uses that URL; confirm it is the intended remote before relying on it.

```powershell
git clone https://github.com/amrelref3iy/SentinalAI.git SentinelAI_V2
Set-Location .\SentinelAI_V2

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

If PowerShell blocks `Activate.ps1`, use `\.venv\Scripts\python.exe` in place of `python` for the remaining commands; this avoids changing the machine-wide execution policy.

For the API runtime, install the backend requirements:

```powershell
python -m pip install -r .\backend\requirements.txt
```

For notebook work and the full test environment, install the root requirements instead; they include the notebook and test dependencies:

```powershell
python -m pip install -r .\requirements.txt
```

Start the API from the repository root:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

The health endpoint is `http://127.0.0.1:8000/health`; FastAPI's interactive API documentation is at `http://127.0.0.1:8000/docs`.

In a second PowerShell window, change to the repository root first, then install and start the frontend:

```powershell
Set-Location .\frontend
npm.cmd install
npm.cmd run dev
```

Open the local Vite URL shown in the terminal (normally `http://localhost:5173`). In local development, leave `VITE_API_BASE_URL` unset so Vite proxies `/health` and `/predict` to `127.0.0.1:8000`. Setting that variable makes the browser call the API directly; the current backend has no CORS middleware, so direct cross-origin access requires a separately configured trusted origin. `.env.example` is a template and must not contain secrets.

Build the frontend with:

```powershell
npm.cmd run build
```

## API

All routes are served at the backend root. The service loads the model artifacts at startup; `/health` reports whether inference is ready.

| Method and path | Request | Response |
| --- | --- | --- |
| `GET /health` | None | JSON with `status`, `ready`, `default_model`, `available_models`, and `error`; status is 503 when model loading is unavailable. |
| `POST /predict` | JSON object with `features` containing exactly the 88 schema fields and optional `model`: `random_forest`, `decision_tree`, `xgboost`, or `all`. Defaults to `xgboost`. | For one model, JSON with `model`, `prediction`, `confidence` (0–1), `confidence_percent` (0–100), and `comparisons` (`null`). For `all`, `comparisons` contains one result per model. |

The backend rejects missing or unexpected feature fields and invalid value types with HTTP 422. A model/artifact readiness error returns HTTP 503. The frontend sends one `/predict` request per CSV row (four concurrent requests); there is no batch prediction endpoint.

## Testing and sample CSVs

Run the backend/API tests from the repository root after installing the root `requirements.txt`:

```powershell
python -m unittest discover -s tests -v
```

The current suite has eight API tests covering health/model loading, XGBoost V4 output and feature order, comparison mode, unseen categories, and input validation. The frontend package has `dev`, `build`, and `preview` scripts; it does not define a frontend test script.

The small files under `tests/test_data/` are also exposed by the Vite development server for the dashboard's sample buttons. They are feature-only CSV uploads; they do not include the target `Label` column and are not ground truth for scoring model predictions.

| File | Verified content | Purpose |
| --- | --- | --- |
| `normal_test.csv` | 100 CIC-IDS2017 BENIGN rows, 88 features | Try a normal-traffic upload in the dashboard. |
| `attack_test.csv` | 1,000 rows: 100 BENIGN and 900 malicious rows across 26 source attack labels, 88 features | Try a diverse mixed-traffic upload in the dashboard. |

The prediction results must be evaluated separately against labeled data; the sample upload files intentionally omit `Label`.

## Author

**Amr Yasser Elrefaiy**

- GitHub: [amrelref3iy](https://github.com/amrelref3iy)
- LinkedIn: [Amr Elrefaiy](https://linkedin.com/in/amr-elrefaiy21)
