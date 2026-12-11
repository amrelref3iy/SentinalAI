# X-IDS Local Demo Runbook

## Start the backend

From the repository root, activate the existing Python environment and run:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Check `http://127.0.0.1:8000/health`. The API must report `ready: true` before inference is available.

## Start the frontend

Install Node.js/npm if they are not present, then:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite local URL shown in the terminal. The development proxy sends health and prediction requests to port 8000. For another backend location, copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL`, and restart Vite.

## Analyze traffic

Use an approved CSV with exact feature headers from `dataset/processed/feature_engineering/inference_schema.json`. An optional `Label` column is ignored. The current API accepts one flow per request, so large CSVs create many inference requests. Review results and predicted labels in Threat Detection; confidence is model confidence, not threat severity. Export downloads the currently filtered rows.

If the API is unavailable, confirm the backend process and `/health` result. Missing or unexpected features are surfaced from the backend validation response. Remove the selected file and choose another CSV to reset the current analysis.
