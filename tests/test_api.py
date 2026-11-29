from fastapi.testclient import TestClient
from app.main import app
from app import main
from app.planner import PlannerUnavailable


def test_actual_local_model_search_memory_detail_and_reset(listings, monkeypatch):
    monkeypatch.setenv("AUTO_SYNC", "0")
    with TestClient(app) as client:
        client.get("/api/session").raise_for_status()
        response = client.post("/api/chat", json={"message":"Find Python backend internships in Bengaluru. I know FastAPI and PostgreSQL."})
        response.raise_for_status()
        first = response.json()
        assert first["tools"] == ["update_preferences","search_jobs"]
        assert first["preferences"]["new_days"] is None
        assert first["preferences"]["internship"] and "FastAPI" in first["preferences"]["query"]
        assert {r["id"] for r in first["results"]} == {"test:city", "test:old"}
        second = client.post("/api/chat", json={"message":"Remote is also fine, but I can only work from India. What is new since yesterday?"}).json()
        assert second["preferences"]["query"] == first["preferences"]["query"]
        assert {r["id"] for r in second["results"]} == {"test:india","test:city","test:unknown"}
        third = client.post("/api/chat", json={"message":"Tell me more about the second one"}).json()
        assert third["tools"] == ["get_job_details"]
        assert second["results"][1]["title"] in third["answer"]
        row = second["results"][0]
        assert row["evidence"] in client.get("/api/jobs/" + row["id"]).json()["description"]
        assert len(client.get("/api/session").json()["turns"]) == 3
        with TestClient(app) as another:
            assert another.get("/api/session").json()["turns"] == []
        client.delete("/api/session").raise_for_status()
        assert client.get("/api/session").json()["results"] == []


def test_api_error_does_not_write_a_conversation(listings, monkeypatch):
    monkeypatch.setenv("AUTO_SYNC","0")
    def unavailable(*args):
        raise PlannerUnavailable("Planner is offline")
    monkeypatch.setattr(main, "plan", unavailable)
    with TestClient(app) as client:
        assert client.get("/api/status").json()["active_jobs"] == len(listings)
        assert client.get("/api/jobs/missing").status_code == 404
        assert client.post("/api/chat", json={"message":" "}).status_code == 422
        client.get("/api/session")
        assert client.post("/api/chat", json={"message":"Find internships"}).status_code == 503
        assert client.get("/api/session").json()["turns"] == []
