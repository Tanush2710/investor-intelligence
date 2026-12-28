# Investor Intelligence

Compare annual reports by company and fiscal year. The dashboard shows revenue, net income, operating income, operating cash flow, assets and liabilities alongside business risks and growth drivers. Ask a follow-up question to find relevant PDF pages or discuss general financial concepts. The browser keeps up to eight recent chat turns in memory.

### Example comparison

Fictional figures in USD millions

| Report | Revenue | Net income | Operating income | Operating cash flow | Assets | Liabilities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Northstar 2025 | 842 | 112 | 159 | 183 | 1,340 | 495 |
| Northstar 2024 | 751 | 96 | 138 | 152 | 1,250 | 489 |
| Meridian 2025 | 687 | 83 | 126 | 141 | 1,180 | 521 |

## How it works

1. **Read the report.** FastAPI accepts any PDF filename. Company and report year are inferred from the excerpts, with optional manual overrides. PyMuPDF extracts text and keeps the original PDF page numbers.
2. **Extract financial metrics.** Targeted page retrieval selects financial-table, IPO terms, risk and business excerpts. Gemini extracts a structured report with historical periods, IPO facts and source pages. Pydantic validates it and Python calculates comparable full-year growth, margins and debt/equity ratios before SQLAlchemy saves the results.
3. **Compare reports.** The dashboard groups figures by metric and displays extracted historical tables and calculated insights. Uploading the same company and year updates the existing record.
4. **Ask a question.** Try “How much cash did operations generate in 2024?” The backend filters by report, ranks pages using the question and recent history, and sends up to twelve excerpts to Gemini with a request for page citations.

The app uses targeted keyword retrieval to keep the service small enough for a free web instance. It avoids a separate vector database and embedding API. It can miss synonyms, scanned tables and information beyond the first 12,000 characters of a page. Verify units, fiscal years and citations against the source before relying on a comparison.

## Bring your own Gemini key

After signing in, paste a [Gemini API key](https://aistudio.google.com/apikey) in the sidebar. Use a key restricted to the Gemini API and check the project’s billing settings. Each upload and chat uses the visitor’s quota. The server never falls back to a host key.

The browser keeps the key in tab session storage across reloads. Select **Clear key** before leaving a shared device. The server receives the key in a request header and forwards it to Google without writing it to the database. Use HTTPS outside localhost. Keep request headers out of proxy logs and monitoring.

A separate HTTP-only session cookie scopes reports to one browser profile. Tabs in that profile share reports. Clearing a key does not erase reports. Losing the cookie removes access to them, though records remain in the database. Existing shared reports stay in the original table and must be uploaded again to appear in a session.

## Run locally

Use Python 3.12. These commands work in Bash.

```bash
git clone https://github.com/Tanush2710/investor-intelligence.git
cd investor-intelligence
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
read -rsp "Dashboard password " APP_PASSWORD && echo
export APP_PASSWORD
uvicorn gemini_app:app
```

Open [localhost on port 8000](http://localhost:8000) and sign in as `demo` with your dashboard password. Upload a public, text-based PDF up to 32 MB and 1,200 pages. Only upload public reports.

## Test without an API key

Run `python smoke.py` after installing dependencies. The test creates a PDF and a temporary SQLite database, mocks Gemini, and checks authentication, repeated uploads, dashboard rendering and chat filtering. GitHub Actions and the Render build run the same checks.

## Deploy

[Deploy on Render](https://render.com/deploy?repo=https://github.com/Tanush2710/investor-intelligence) with the included [Blueprint](render.yaml). Check the free plan and [Gemini model availability](https://ai.google.dev/gemini-api/docs/pricing) before deploying.

| Environment variable | Purpose |
| --- | --- |
| `APP_PASSWORD` | Required shared password. Use a long random value. |
| `GEMINI_MODEL` | Defaults to `gemini-3.5-flash-lite`. Choose a model that supports structured output. |
| `DATABASE_URL` | Optional PostgreSQL connection string with TLS. Set before uploading for persistent storage. |

The default SQLite file lives in temporary storage. Render can lose it during restarts or deployments. A free Neon database can keep records across deployments. Switching databases does not copy existing data.

The app limits Gemini requests to four per minute per browser session and 60 overall per minute per worker. Provider quotas also apply. Only upload public reports. The app stores extracted text and sends selected excerpts and questions to Google, which may use free-tier inputs to improve its products.

## Credits

The dashboard template and styles are adapted from [Sandesh Hase’s Investor Intelligence Platform](https://github.com/Sandesh-hase/AI-Powered-Investor-Intelligence-Platform/tree/7f20516196308ab452d85186e2a77abaf6427e04). This version replaces the Azure services with Gemini, local text ranking and a choice of SQLite or PostgreSQL.

## IPO analysis limitations
The new dashboard derives ratios and year-over-year changes from labeled, comparable full-year figures, and highlights positive/negative cash conversion. It does not provide buy/sell ratings or current market data. Unknown units, unidentified years, ambiguous unlabeled numbers and scans require user review. Retrieval is synonym-aware keyword search, not dense vector RAG; selected pages are sent to Gemini. Report sources are AI-extracted citations and must be checked against the PDF. Temporary SQLite storage can be lost on redeploy.

## Extended IPO intelligence
The dashboard separates source-cited disclosure analysis (risk, growth and valuation) from calculated historical signals. Additional ratios include current ratio, interest coverage, free cash flow, net debt, cash conversion, ROE/ROA and revenue CAGR, where comparable reported values exist. Chat supports Auto, Report analysis and General finance modes, plus suggested questions. Page selection is interleaved across topic groups; `REPORT_CONTEXT_CHARS` configures the upload excerpt budget (default 240000, bounded to 80000–300000 characters). The limit is not a promise to capture every material fact. Reupload earlier reports for the new fields.
