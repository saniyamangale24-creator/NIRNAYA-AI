# NIRNAYA-AI - Financial Life Companion

**Agentic AI Financial Life Companion**

NIRNAYA is a Streamlit personal-finance dashboard for transaction analysis, budgeting, financial goals, cash-flow forecasts, document extraction, and AI-assisted financial Q&A.

## Run locally

Use Python 3.11 or newer. From the project folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --theme.base=dark
```

The app opens at `http://localhost:8501`. Use the demo dataset or upload CSV/Excel files. PDF and DOCX extraction needs readable text; OCR for scanned PDFs is not included. Sending document text to Gemini for indexing requires explicit consent in the upload flow.

## AI configuration

Copy `.env.example` to `.env` and set `GEMINI_API_KEY` for Gemini explanations and RAG embeddings. Local dashboard calculations work without Gemini. Keep `.env` private.

For Streamlit Community Cloud, add the required values in the app's **Settings → Secrets** as TOML instead of uploading `.env`:

```toml
GEMINI_API_KEY = "your-gemini-api-key"
SUPABASE_URL = "https://your-project-ref.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "your-supabase-publishable-key"
NIRNAYA_REQUIRE_AUTH = true
NIRNAYA_SUPABASE_STORAGE_ENABLED = false
```

Only enable Supabase storage after reviewing and applying the documented schema safely. Never paste real values into README or commit them.

## Supabase authentication

Email/password sign-in is implemented and has been successfully used with this project. Configure `SUPABASE_URL` and a public `SUPABASE_PUBLISHABLE_KEY` (or legacy `SUPABASE_ANON_KEY`) in `.env`; never use a secret/service-role key. See [SUPABASE_SETUP.md](SUPABASE_SETUP.md).

Google sign-in is not currently exposed in the app UI. Email confirmation is controlled by Supabase Auth; see [SUPABASE_SETUP.md](SUPABASE_SETUP.md) for the intended confirmation flow and redirect setup. Custom SMTP is optional and only needed if Supabase's built-in sender does not meet your email-delivery needs.

## Data storage and deployment

Local development stores goals in SQLite. That shared local store is not suitable for multi-user deployment. With authentication, local goal files are separated by user, while uploaded transactions and document indexes remain in the current Streamlit session unless explicitly saved.

Optional Supabase goal storage and explicit transaction/document save actions are implemented, but disabled until the draft schema is reviewed and applied. The schema enables row-level security and grants database access only to authenticated users. Run the read-only preflight in `SUPABASE_SETUP.md` first; do not apply the draft if any target table already exists without reviewing its current schema and policies. Set `NIRNAYA_SUPABASE_STORAGE_ENABLED=true` only after the migration and user-isolation checks pass. Set `NIRNAYA_REQUIRE_AUTH=true` for deployment so the app does not fall back to local-development mode.

## Current limitations

- Scanned PDF pages need OCR.
- Bank statement extraction supports common text-based table layouts, not every bank format. Review extracted rows before relying on totals.
- Gemini and Google OAuth live flows need separate end-to-end verification.
- Forecasts and recommendations use the selected or entered data and are informational.

## Project map

- `app.py` - Streamlit UI, uploads, dashboard, budgets, goals, forecasts, and assistant flow.
- `finance_tools.py` - local summaries, spending analysis, anomaly detection, and Gemini responses.
- `document_processor.py` - PDF text, metadata, page tracking, and chunk extraction.
- `transaction_extractor.py` - table-based extraction from text PDFs.
- `transaction_categorizer.py` - conservative keyword category suggestions.
- `rag_engine.py` - Gemini embeddings, FAISS indexing, retrieval, and document answers.
- `nirnaya_auth.py` - Supabase configuration and auth helpers.
- `supabase_storage.py` - user-scoped persistence adapters.
- `supabase_schema_draft.sql` - review-only schema proposal; it has not been applied.
