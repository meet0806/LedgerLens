"""Single-user demo. Run only on localhost."""
import csv
import io
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from matching import batch
from retrieval import retrieve
from workflow import MODEL, workflow

ROOT = Path(__file__).parent
DB = ROOT / "reviews.sqlite"
app = FastAPI(title="LedgerLens", version="1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
CASES = {c["id"]: c for c in batch()}


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS events (
        seq INTEGER PRIMARY KEY, case_id TEXT, status TEXT, changed TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    return db


def records():
    with closing(connect()) as db:
        latest = {r["case_id"]: r["status"] for r in db.execute(
            "SELECT case_id, status FROM events ORDER BY seq")}
    return [{**c, "status": latest.get(c["id"], "Open") if c["flags"] else "Matched"}
            for c in CASES.values()]


def exception(case_id):
    if case_id not in CASES or not CASES[case_id]["flags"]:
        raise HTTPException(404, "Unknown exception")
    return CASES[case_id]


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/batch")
def overview():
    return {"rows": records(), "model": MODEL,
            "embeddings": os.getenv("AP_EMBEDDINGS", "semantic")}


@app.get("/api/cases/{case_id}/policies")
def evidence(case_id: str):
    return retrieve(exception(case_id)["flags"])


@app.post("/api/cases/{case_id}/draft")
def draft(case_id: str):
    return workflow.invoke(exception(case_id))


class Review(BaseModel):
    status: Literal["Reviewed", "Open"]


@app.post("/api/cases/{case_id}/review")
def review(case_id: str, decision: Review):
    exception(case_id)
    with closing(connect()) as db, db:
        db.execute("INSERT INTO events(case_id,status) VALUES (?,?)", (case_id, decision.status))
    return {"status": decision.status}


@app.get("/api/report.csv")
def report():
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(["Row", "Invoice", "Vendor", "PO", "Amount USD", "Flagged USD", "Findings", "Status"])
    for r in records():
        writer.writerow([r["id"], r["invoice"], r["vendor"], r["po"], f'{r["total"]/100:.2f}',
                         f'{r["exposure"]/100:.2f}', " | ".join(r["flags"]), r["status"]])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="invoice-review.csv"'})
