import csv, io, json, os, re, sqlite3, time
from pathlib import Path
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")
app = FastAPI()
app.add_middleware(CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://127.0.0.1:5500").rstrip("/")],
    allow_methods=["*"], allow_headers=["*"])

def db_path(session):
    if not re.fullmatch(r"[a-zA-Z0-9-]{10,50}", session):
        raise HTTPException(400, "Invalid session.")
    return BASE / f"session_{session}.db"

def load_csv(text, path):
    rows = [r for r in csv.reader(io.StringIO(text)) if any(r)]
    if len(rows) < 2:
        raise HTTPException(400, "The CSV needs a header and at least one row.")
    cols = []
    for i, h in enumerate(rows[0]):
        name = re.sub(r"\W+", "_", h.strip().lower()).strip("_") or f"col{i}"
        cols.append(f"{name}_{i}" if name in cols else name)
    body = [[r[i] if i < len(r) and r[i] != "" else None for i in range(len(cols))] for r in rows[1:]]

    def kind(i):
        values = [r[i] for r in body if r[i] is not None]
        for name, cast in (("INTEGER", int), ("REAL", float)):
            try:
                for v in values:
                    cast(v)
                return name
            except ValueError:
                pass
        return "TEXT"

    con = sqlite3.connect(path)
    with con:
        con.execute("DROP TABLE IF EXISTS data")
        con.execute("CREATE TABLE data (%s)" % ",".join(f'"{c}" {kind(i)}' for i, c in enumerate(cols)))
        con.executemany("INSERT INTO data VALUES (%s)" % ",".join("?" * len(cols)), body)
    con.close()
    return {"columns": cols, "count": len(body), "preview": body[:5]}

@app.post("/api/upload")
async def upload(request: Request, x_session: str = Header()):
    raw = await request.body()
    if len(raw) > 5_000_000:
        raise HTTPException(400, "Use a CSV under 5 MB.")
    return load_csv(raw.decode("utf-8-sig", errors="replace"), db_path(x_session))

@app.post("/api/sample")
def sample(x_session: str = Header()):
    text = (BASE / "data" / "students.csv").read_text(encoding="utf-8")
    return load_csv(text, db_path(x_session))
def ask_llm(question, path):
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise HTTPException(500, "GROQ_API_KEY is not set.")
    con = sqlite3.connect(path)
    schema = con.execute("SELECT sql FROM sqlite_master WHERE name='data'").fetchone()[0]
    examples = con.execute("SELECT * FROM data LIMIT 3").fetchall()
    con.close()
    system = (f"Write one SQLite SELECT query. Schema: {schema}\nExample rows: {examples}\n"
              'Reply only with JSON: {"sql": "...", "explanation": "two simple sentences"}. '
              'If the data cannot answer, use an empty string for sql.')
    res = requests.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
              "temperature": 0,
              "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": system},
                           {"role": "user", "content": question}]},
        timeout=60)
    if not res.ok:
        raise HTTPException(502, f"Groq error {res.status_code}: {res.text[:200]}")
    try:
        reply = json.loads(res.json()["choices"][0]["message"]["content"])
        sql = reply["sql"].strip().rstrip(";")
    except (AttributeError, KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(502, "The model gave an unclear reply. Try again.")
    if not sql:
        raise HTTPException(400, "This dataset can't answer that question.")
    return sql, reply.get("explanation", "")
def run_sql(sql, path):
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
    start = time.time()
    con.set_progress_handler(lambda: time.time() - start > 3, 10000)
    try:
        cur = con.execute(sql)
        return [d[0] for d in cur.description], cur.fetchmany(200)
    except (sqlite3.Error, sqlite3.Warning, TypeError) as e:
        raise HTTPException(400, f"Query failed: {e}")
    finally:
        con.close()
class Question(BaseModel):
    question: str
    previous_question: str = ""
    previous_sql: str = ""
    definitions: list[str] = []

class Query(BaseModel):
    sql: str

def session_db(session):
    path = db_path(session)
    if not path.exists():
        raise HTTPException(400, "Load your dataset again.")
    return path

def retrieve(definitions, question):
    words = set(re.findall(r"\w+", question.lower()))
    found = []
    for item in definitions:
        term = re.split(r"\bmeans\b|=", item.lower())[0]
        keys = {w for w in re.findall(r"\w+", term) if len(w) > 2}
        if keys and keys <= words:
            found.append(item)
    return found[:5]

@app.post("/api/query")
def query(q: Question, x_session: str = Header()):
    path = session_db(x_session)
    text = q.question
    if q.previous_sql:
        text = (f"Previous question: {q.previous_question}\nPrevious SQL: {q.previous_sql}\n"
                f"Follow-up: {q.question}\nKeep earlier filters unless told otherwise.")
    used = retrieve(q.definitions, f"{q.previous_question} {q.question}")
    if used:
        text += "\nUse these definitions: " + "; ".join(used)
    sql, explanation = ask_llm(text, path)
    columns, rows = run_sql(sql, path)
    return {"question": q.question, "sql": sql, "explanation": explanation,
            "columns": columns, "rows": rows, "used": used}

@app.post("/api/run")
def run(q: Query, x_session: str = Header()):
    path = session_db(x_session)
    sql = q.sql.strip().rstrip(";")
    if not sql.lower().startswith("select"):
        raise HTTPException(400, "Only SELECT queries are allowed.")
    columns, rows = run_sql(sql, path)
    return {"sql": sql, "columns": columns, "rows": rows}

@app.post("/api/xray")
def xray(q: Query, x_session: str = Header()):
    path = session_db(x_session)
    sql = q.sql.strip().rstrip(";")
    masked = re.sub(r"'[^']*'|\"[^\"]*\"", lambda m: "_" * len(m.group()), sql).lower()
    if len(re.findall(r"\bselect\b", masked)) != 1 or re.search(r"\b(join|union|over|with)\b", masked):
        raise HTTPException(400, "X-ray works on simple filter and group queries.")

    def find(pattern):
        m = re.search(pattern, masked)
        return m.start() if m else len(sql)

    where, group = find(r"\bwhere\b"), find(r"\bgroup\s+by\b")
    end = min(find(r"\border\s+by\b"), find(r"\blimit\b"))

    def count(query_text):
        return run_sql(f"SELECT COUNT(*) FROM ({query_text})", path)[1][0][0]

    steps = [{"name": "All rows", "count": count("SELECT * FROM data")}]
    if where < len(sql):
        clause = sql[where:min(group, end)]
        steps.append({"name": clause, "count": count(f"SELECT * FROM data {clause}")})
    if group < len(sql):
        steps.append({"name": sql[group:end], "count": count(sql[:end])})
    steps.append({"name": "Final result", "count": count(sql)})
    return {"steps": steps}

@app.post("/api/dashboard")
def dashboard(x_session: str = Header()):
    path = session_db(x_session)
    con = sqlite3.connect(path)
    schema = con.execute("SELECT sql FROM sqlite_master WHERE name='data'").fetchone()[0]
    con.close()
    prompt = (f"Schema: {schema}\nWrite 4 useful SQLite SELECT queries for a dashboard. "
              "Each returns a text label column then a numeric column, at most 10 rows. "
              'Reply only with JSON: {"charts": [{"title": "...", "sql": "..."}]}')
    res = requests.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.getenv('GROQ_API_KEY')}"},
        json={"model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
              "response_format": {"type": "json_object"},
              "messages": [{"role": "user", "content": prompt}]},
        timeout=60)
    if not res.ok:
        raise HTTPException(502, f"Groq error {res.status_code}")
    charts = []
    try:
        items = json.loads(res.json()["choices"][0]["message"]["content"])["charts"][:4]
        for item in items:
            try:
                columns, rows = run_sql(item["sql"], path)
                charts.append({"title": item["title"], "columns": columns, "rows": rows[:10]})
            except HTTPException:
                pass
    except (KeyError, TypeError, ValueError):
        raise HTTPException(502, "The model gave an unclear reply. Try again.")
    return {"charts": charts}