import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import timedelta

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb

from .db import connect, initialize
from .models import Message, Preferences
from .planner import PlannerUnavailable, plan
from .search import get_job, lookup, public_job
from .settings import ROOT
from .sync import sync_all

PLANNER = "Qwen2.5 3B · local"
COOKIE = "shortlist_session"


async def refresh_loop():
    while True:
        try:
            await asyncio.to_thread(sync_all)
        except Exception:
            logging.exception("Index refresh failed")
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(app):
    initialize()
    worker = asyncio.create_task(refresh_loop()) if os.getenv("AUTO_SYNC", "1") == "1" else None
    yield
    if worker:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


app = FastAPI(title="Shortlist", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "web/index.html")


@app.get("/api/status")
def status():
    with connect() as conn:
        row = conn.execute("""SELECT (SELECT count(*) FROM jobs WHERE active) AS active_jobs,
                   count(succeeded_at) AS boards, max(succeeded_at) AS updated_at FROM boards""").fetchone()
    return {**row, "planner": PLANNER}


def session_id(request):
    try:
        return uuid.UUID(request.cookies.get(COOKIE, ""))
    except ValueError:
        return None


def session(conn, request, response):
    sid = session_id(request)
    if sid:
        row = conn.execute("SELECT * FROM sessions WHERE id=%s FOR UPDATE", (sid,)).fetchone()
        if row:
            return row
    sid = uuid.uuid4()
    row = conn.execute("INSERT INTO sessions(id) VALUES (%s) RETURNING *", (sid,)).fetchone()
    response.set_cookie(COOKIE, str(sid), httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", max_age=int(timedelta(days=30).total_seconds()))
    return row


@app.get("/api/session")
def read_session(request: Request, response: Response):
    with connect() as conn:
        row = session(conn, request, response)
        prefs = Preferences(**row["preferences"])
        results = [public_job(job, prefs) for rid in row["result_ids"] if (job := get_job(conn, rid))]
    return {"preferences": prefs, "turns": row["turns"], "results": results,
            "answer": row["turns"][-1]["answer"] if row["turns"] else ""}


@app.delete("/api/session")
def reset(request: Request, response: Response):
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id=%s", (session_id(request),))
    response.delete_cookie(COOKIE)
    return {"reset": True}


@app.get("/api/jobs/{job_id}")
def detail(job_id: str):
    with connect() as conn:
        job = get_job(conn, job_id)
        if not job:
            raise HTTPException(404, "This opening is no longer in the index.")
        return public_job(job, Preferences(), detail=True)


@app.post("/api/chat")
def chat(body: Message, request: Request, response: Response):
    with connect() as conn:
        row = session(conn, request, response)
        prefs = Preferences(**row["preferences"])
        previous = [get_job(conn, rid) for rid in row["result_ids"]]
        try:
            action, updated = plan(body.message, prefs, [j["title"] if j else "(closed)" for j in previous])
        except PlannerUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc

        tools = []
        if action.tool == "get_job_details":
            tools.append("get_job_details")
            job = previous[action.rank-1] if action.rank <= len(previous) else None
            if job:
                shown = public_job(job, prefs)
                answer = f'{job["title"]} at {job["company"]}. The posting says “{shown["evidence"]}”'
            else:
                answer = "That match is unavailable. Search again to see current openings."
            matches = [j for j in previous if j]
        else:
            if updated != prefs:
                tools.append("update_preferences")
            tools.append("search_jobs")
            matches = lookup(conn, updated)
            answer = (f"Showing {len(matches)} ranked opening{'s' if len(matches) != 1 else ''}."
                      if matches else "No current openings match these filters. Try another location or a broader role.")
        turns = (row["turns"] + [{"query": body.message, "answer": answer}])[-10:]
        conn.execute("""UPDATE sessions SET preferences=%s, turns=%s, result_ids=%s,updated_at=now()
                        WHERE id=%s""", (Jsonb(updated.model_dump()), Jsonb(turns),
                                         Jsonb([j["id"] for j in matches]), row["id"]))
        return {"preferences": updated, "answer": answer, "turns": turns,
                "results": [public_job(j, updated) for j in matches], "tools": tools, "planner": PLANNER}
