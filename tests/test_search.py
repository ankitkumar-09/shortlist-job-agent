from app import db, sync
from app.geography import geography, is_internship
from app.models import Preferences
from app.preferences import grounded_preferences
from app.search import lookup, public_job
from evaluation.run import metrics


def test_geography_and_internship():
    assert geography("Bangalore", "Distributed Systems Engineer")[1:] == (["india"], "", False)
    assert geography("Remote, Canada", "Data Engineer")[1:] == (["canada"], "", True)
    assert is_internship("Co-op Software Engineer")
    assert not is_internship("International Program Manager")


def test_preferences_ignore_invented_restrictions_and_keep_skills():
    current = Preferences(query="backend engineering", location="Bengaluru")
    new = grounded_preferences("I also use FastAPI", current, Preferences(country="Canada", new_days=1))
    assert new.country is None and new.new_days is None and new.location == current.location
    assert "backend engineering" in new.query and "FastAPI" in new.query
    initial = grounded_preferences("Python backend internships", Preferences(),
                                   Preferences(query="Python backend internships", internship=True))
    assert initial.query == "Python backend" and initial.internship
    changed = grounded_preferences("Remote is also fine. Since yesterday.", new, Preferences())
    assert (changed.remote, changed.new_days, changed.query) == ("include", 1, new.query)


def test_hard_filters_and_evidence(listings):
    prefs = Preferences(query="Python backend", location="Bengaluru", country="India",
                        remote="include", internship=True, new_days=1)
    with db.connect() as conn:
        for mode in ("keyword", "vector", "hybrid"):
            rows = lookup(conn, prefs, mode)
            assert {j["id"] for j in rows} == {"test:india", "test:unknown", "test:city"}
            assert rows[-1]["id"] == "test:unknown"
            assert "unconfirmed" in public_job(rows[-1], prefs)["eligibility"]
            for row in rows:
                assert public_job(row, prefs)["evidence"] in row["description"]


def test_refresh_lifecycle_and_failed_board(listings, monkeypatch):
    def unexpected_embed(_):
        raise AssertionError("Unchanged text was re-embedded")
    monkeypatch.setattr(sync, "encode", unexpected_embed)
    monkeypatch.setattr(sync, "fetch_board", lambda board: listings[:2])
    assert sync.sync_board("test").startswith("2 active, 0 embedded")
    with db.connect() as conn:
        active = conn.execute("SELECT id,first_seen FROM jobs WHERE active ORDER BY id").fetchall()
        assert len(active) == 2
    def failed(_):
        raise ValueError("Incomplete board response")
    monkeypatch.setattr(sync, "fetch_board", failed)
    assert sync.sync_board("test").startswith("failed:")
    with db.connect() as conn:
        assert conn.execute("SELECT id,first_seen FROM jobs WHERE active ORDER BY id").fetchall() == active
    monkeypatch.setattr(sync, "fetch_board", lambda board: [])
    assert sync.sync_board("test").startswith("0 active")
    with db.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM jobs WHERE active").fetchone()["n"] == 0


def test_rank_metrics():
    scores = metrics(["a","b","c"], {"a":2, "b":1})
    assert scores == {"precision_at_5": 0.4, "ndcg_at_5": 1.0}
