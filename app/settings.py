import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
MODELS = RUNTIME / "models"
DB = os.getenv("DATABASE_URL", f"host={RUNTIME / 'socket'} port=7432 dbname=shortlist user=shortlist")
MODEL_API = os.getenv("PLANNER_URL", "http://127.0.0.1:8865/v1").rstrip("/")
MODEL_NAME = os.getenv("PLANNER_MODEL", "shortlist-planner")
BOARDS = {
    "razorpaysoftwareprivatelimited": "Razorpay", "gitlab": "GitLab", "rubrik": "Rubrik",
    "grafanalabs": "Grafana Labs", "cockroachlabs": "Cockroach Labs", "launchdarkly": "LaunchDarkly",
    "twilio": "Twilio", "figma": "Figma", "deliveroo": "Deliveroo", "duolingo": "Duolingo",
}
