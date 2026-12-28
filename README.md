# RAG-Based Investor Intelligence System

## About

**[Live dashboard · Deployed on Render](https://investor-intelligence-gemini.onrender.com)** · [Architecture](#architecture) · [Run locally](#run-locally) · [Deploy](#deploy)

Use **retrieval-augmented generation (RAG)** and **Gemini generative AI (GenAI)** to compare annual reports and IPO filings. Ask why cash flow changed, inspect the reported figures and follow citations back to the PDF.

### How the AI works

- **Document retrieval.** The app ranks PDF pages by keywords and synonyms, then draws excerpts from across the selected reports so you can compare companies and fiscal years.
- **Generative AI.** Gemini extracts structured financial data and explains disclosures using the retrieved passages. Pydantic validates the response structure, and Python calculates ratios and growth rates.
- **Agentic AI patterns.** The app combines task routing, conversational memory and retrieval in a predefined workflow. For example, after “How did operating cash flow change?”, asking “Why?” triggers a new search that includes the previous question. The application controls these steps. Gemini does not independently plan tasks or execute trades.

## Get started

1. Sign in as `demo` with the dashboard password provided by the person running the deployment.
2. Add your [Gemini API key](https://aistudio.google.com/apikey) in the sidebar. Uploads and chat use your Google project’s quota.
3. Upload a public, text-based PDF up to 32 MB and 1,200 pages. Check the detected company and fiscal year. Uploading the same company and year replaces that record in your session.
4. Add another report to compare companies or years. Select **Report analysis** to ask about a filing, **General finance** for concepts, or **Auto** to let the app choose.

> **Try asking** “Did operating cash flow grow as fast as net income in 2024? Show the figures for both years and cite the PDF pages.”

## What you can compare

| View | What to look for |
| --- | --- |
| Financial statements | Revenue, operating income, net income, operating cash flow, assets and liabilities |
| Growth and profitability | Year-over-year changes, revenue CAGR, margins and returns on equity and assets |
| Cash flow and debt | Free cash flow, cash conversion, net debt, debt-to-equity, current ratio and interest coverage |
| IPO disclosures | Offer terms, risk factors, growth drivers and valuation disclosures with source references |

Calculated metrics depend on the available inputs. Check that fiscal periods, currencies and units match before comparing reports.

### Example comparison

Fictional figures in USD millions

| Report | Revenue | Net income | Operating income | Operating cash flow | Assets | Liabilities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Northstar 2025 | 842 | 112 | 159 | 183 | 1,340 | 495 |
| Northstar 2024 | 751 | 96 | 138 | 152 | 1,250 | 489 |
| Meridian 2025 | 687 | 83 | 126 | 141 | 1,180 | 521 |

## Architecture

```mermaid
flowchart TD
    UI[Browser dashboard] --> API[FastAPI]
    API -->|Upload PDF| PDF[PyMuPDF page extraction]
    PDF --> Topics[Select financial, IPO and risk excerpts]
    Topics --> Extract[Gemini structured extraction]
    Extract --> Validate[Pydantic validation]
    Validate --> Calc[Python financial calculations]
    Calc --> DB[(SQLite or PostgreSQL via SQLAlchemy)]
    PDF -->|Page text and numbers| DB
    DB -->|Session metrics| UI
    API -->|Report question| Rank[Keyword ranking with recent chat history]
    DB -->|Selected report pages| Rank
    Rank -->|Balanced excerpts| Chat[Gemini report analysis]
    Chat -->|Answer with page references| UI
```

**During upload**, the app selects excerpts across multiple topics so that financial tables, business descriptions and risk disclosures share the available context. It stores extracted text and structured results for later comparison.

**During report chat**, the app ranks pages using keywords, synonyms and recent conversation history. The browser retains up to eight recent turns in memory. This approach requires no embedding service or vector database.

## Accuracy and privacy

Search can miss unfamiliar wording, scanned tables and text beyond the first 12,000 characters of a page. Verify cited pages, figures and units against the PDF. The dashboard provides research support without live market prices or buy/sell ratings.

**Use public reports only.** The app stores extracted text and sends selected excerpts and questions to Google. Google may use free-tier inputs to improve its products.

### Keys and sessions

Restrict your key to the Gemini API and check your billing settings. The server never falls back to a host key.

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

### Test without an API key

Run `python smoke.py` after installing dependencies. The test creates a PDF and a temporary SQLite database, mocks Gemini, and checks authentication, repeated uploads, dashboard rendering and chat filtering. GitHub Actions and the Render build run the same checks.

## Deploy

The [hosted dashboard](https://investor-intelligence-gemini.onrender.com) runs on Render. Follow these steps to deploy your own instance.

[Deploy on Render](https://render.com/deploy?repo=https://github.com/Tanush2710/investor-intelligence) with the included [Blueprint](render.yaml). Check the free plan and [Gemini model availability](https://ai.google.dev/gemini-api/docs/pricing) before deploying.

| Environment variable | Purpose |
| --- | --- |
| `APP_PASSWORD` | Required shared password. Use a long random value. |
| `GEMINI_MODEL` | Defaults to `gemini-3.5-flash-lite`. Choose a model that supports structured output. |
| `DATABASE_URL` | Optional PostgreSQL connection string with TLS. Set before uploading for persistent storage. |
| `REPORT_CONTEXT_CHARS` | Upload excerpt budget in characters. Defaults to 240,000 with a range of 80,000–300,000. |

The default SQLite file lives in temporary storage. Render can lose it during restarts or deployments. A free Neon database can keep records across deployments. Switching databases does not copy existing data.

The app limits Gemini requests to four per minute per browser session and 60 overall per minute per worker. Provider quotas also apply.
