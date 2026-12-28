# Investor Intelligence

Compare annual reports by company and fiscal year. The dashboard shows revenue, net income, operating income, operating cash flow, assets and liabilities alongside business risks and growth drivers. Ask a follow-up question to find the relevant PDF pages.

### Example comparison

Fictional figures in USD millions

| Report | Revenue | Net income | Operating income | Operating cash flow | Assets | Liabilities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Northstar 2025 | 842 | 112 | 159 | 183 | 1,340 | 495 |
| Northstar 2024 | 751 | 96 | 138 | 152 | 1,250 | 489 |
| Meridian 2025 | 687 | 83 | 126 | 141 | 1,180 | 521 |

## How it works

1. **Read the report.** FastAPI accepts a PDF named `2024_Microsoft.pdf`. PyMuPDF extracts text and keeps the original PDF page numbers.
2. **Extract financial metrics.** Five keyword searches select up to 20 pages. Gemini returns structured JSON, which Pydantic validates before SQLAlchemy saves the results.
3. **Compare reports.** The dashboard groups figures by metric. Uploading the same company and year updates the existing record.
4. **Ask a question.** Try “How much cash did operations generate in 2024?” The backend filters by report, ranks pages by keyword overlap and sends up to ten excerpts to Gemini with a request for page citations.

The app uses keyword retrieval to keep the service small enough for a free web instance. It avoids a separate vector database and embedding API. It can miss synonyms, scanned tables and information beyond the first 8,000 characters of a page. Verify units, fiscal years and citations against the source before relying on a comparison.

## Run locally

Use Python 3.12 and a [Gemini API key](https://aistudio.google.com/apikey). These commands work in Bash.

```bash
git clone https://github.com/Tanush2710/investor-intelligence.git
cd investor-intelligence
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
read -rsp "Gemini key " GEMINI_API_KEY && echo
read -rsp "Dashboard password " APP_PASSWORD && echo
export GEMINI_API_KEY APP_PASSWORD
uvicorn gemini_app:app
```

Open [localhost on port 8000](http://localhost:8000) and sign in as `demo` with your dashboard password. Upload a public, text-based PDF up to 16 MB and 400 pages. Everyone with the password shares the same reports.

## Test without an API key

Run `python smoke.py` after installing dependencies. The test creates a PDF and a temporary SQLite database, mocks Gemini, and checks authentication, repeated uploads, dashboard rendering and chat filtering. GitHub Actions and the Render build run the same checks.

## Deploy

[Deploy on Render](https://render.com/deploy?repo=https://github.com/Tanush2710/investor-intelligence) with the included [Blueprint](render.yaml). Check the free plan and [Gemini model availability](https://ai.google.dev/gemini-api/docs/pricing) before deploying.

| Environment variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Required server-side key. Keep billing disabled for free-tier use. |
| `APP_PASSWORD` | Required shared password. Use a long random value. |
| `GEMINI_MODEL` | Defaults to `gemini-2.5-flash-lite`. Choose a model that supports structured output. |
| `DATABASE_URL` | Optional PostgreSQL connection string with TLS. Set before uploading for persistent storage. |

The default SQLite file lives in temporary storage. Render can lose it during restarts or deployments. A free Neon database can keep records across deployments. Switching databases does not copy existing data.

The app limits Gemini requests to four per minute per worker. Provider quotas also apply. Only upload public reports. The app stores extracted text and sends selected excerpts and questions to Google, which may use free-tier inputs to improve its products.

## Credits

The dashboard template and styles are adapted from [Sandesh Hase’s Investor Intelligence Platform](https://github.com/Sandesh-hase/AI-Powered-Investor-Intelligence-Platform/tree/7f20516196308ab452d85186e2a77abaf6427e04). This version replaces the Azure services with Gemini, local text ranking and a choice of SQLite or PostgreSQL.
