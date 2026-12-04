# CMA IDP Final Validated

This version fixes the defects found in the prior exported workbook:

- Page 2 is classified as Profit and Loss, not Balance Sheet.
- Page 4 is classified as Fixed Assets, not Balance Sheet.
- Page titles, signatures and footer text are excluded from editable tables.
- Balance Sheet and P&L use four accounting columns.
- Partners Capital and Fixed Assets use statement-specific ten-column boundaries.
- Every page still receives an exact replica image sheet and Raw OCR audit data.

## Replace existing project

Copy all files into the existing `CMA_IDP_App` folder, preserving `.git` and `venv`.

```bat
venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## GitHub

```bat
git add .
git commit -m "Fix statement classification and column reconstruction"
git push
```

## Optional local AI review
Install Ollama, then run `ollama pull qwen2.5:7b` and `ollama serve`. Select **Use Ollama AI to repair OCR rows** in the app. The deterministic parser runs first; AI is restricted from inventing missing figures and marks confidence below 85 for review. Streamlit Community Cloud cannot access Ollama on a laptop. Use a company-controlled private Ollama server and set `OLLAMA_URL` for cloud use.

## Timeout fix

- Ollama timeout increased to 600 seconds.
- Model is warmed up once and retained for 30 minutes.
- AI reviews at most 12 rows per request.
- Each timed-out batch retries once.
- A timed-out AI batch no longer crashes the app. Deterministic OCR rows are retained and marked Review.
