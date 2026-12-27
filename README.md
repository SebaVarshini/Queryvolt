# ⚡ QueryVolt

Ask questions about any CSV in plain English and get the SQL, a result table and charts.

**Live app:** https://queryvolt.vercel.app

## Features
- Upload a CSV or use the sample student data
- Plain-English questions, by typing or voice
- Generated SQL with a simple explanation
- Edit and re-run the SQL
- Follow-up questions
- Your own term definitions (keyword-based retrieval)
- Query X-ray showing row counts at each step
- Charts and a one-click dashboard
- Query history, copy table and CSV download

## Architecture
```
Frontend (Vercel) ──► FastAPI (Render) ──► Groq LLM
                            │
                            ▼
                     SQLite (per session)
```

## Tech stack
HTML, CSS, JavaScript, Chart.js, Python, FastAPI, SQLite, Groq (`openai/gpt-oss-20b`)

## Run locally
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:
```
GROQ_API_KEY=your_key
GROQ_MODEL=openai/gpt-oss-20b
FRONTEND_URL=http://127.0.0.1:5500
```

Start the backend:
```bash
uvicorn app:app --reload
```

In a second terminal:
```bash
cd frontend
python -m http.server 5500
```
Open http://127.0.0.1:5500

## Safety
Queries run on a read-only SQLite connection that blocks write operations.

## Limitations
- One CSV table at a time, up to 5 MB
- Results are limited to 200 rows
- The model can misread vague questions, so check the SQL
- Column names, sample rows and questions are sent to Groq
- The free server may take about a minute to wake up