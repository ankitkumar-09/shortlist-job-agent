from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest
from app import db
from app.sync import store_board


@pytest.fixture
def isolated_db(monkeypatch):
    # Always override the database name, including when DATABASE_URL is supplied.
    name = "shortlist_test_" + uuid4().hex
    with psycopg.connect(db.DB, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        monkeypatch.setattr(db, "DB", make_conninfo(db.DB, dbname=name))
        try:
            db.initialize()
            yield
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def record(key, title, location):
    return {"id": "test:" + key, "title": title, "location": location,
            "description": "Build backend software with Python, FastAPI and PostgreSQL.",
            "url": "https://example.org/jobs/" + key, "source_updated": "2026-11-01"}


@pytest.fixture
def listings(isolated_db):
    jobs = [record("city", "Backend Engineering Intern", "Bangalore"),
            record("india", "Backend Engineer Intern", "Remote, India"),
            record("unknown", "Software Engineering Internship", "Remote"),
            record("us", "Backend Intern", "Remote, United States"),
            record("emea", "Backend Intern", "Remote, EMEA"),
            record("old", "Data Engineering Internship", "Bengaluru"),
            record("senior", "Staff Backend Engineer", "Bengaluru")]
    with db.connect() as conn:
        store_board(conn, "test", jobs)
        conn.execute("UPDATE jobs SET first_seen=now()-interval '30 days' WHERE id='test:old'")
    return jobs
