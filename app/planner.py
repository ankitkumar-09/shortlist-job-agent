import json

import httpx
from .models import Plan
from .preferences import grounded_preferences
from .settings import MODEL_API, MODEL_NAME


class PlannerUnavailable(Exception):
    pass


SYSTEM = """You route requests in a job-search application. Produce a JSON tool call only.
Choose search_jobs for searches and preference changes. Choose get_job_details only to explain/open
a particular previously shown match. rank is the ordinal in the previous list (1..5).
updates is a PATCH. Omit fields the user did not ask to change. Do not infer a skill, location,
internship, or country requirement from a job description. Keep existing search skills and role
when the user changes only geographic or time preferences. query contains the English role, field,
skills or work interests for retrieval; exclude filters, conversational words and ordinals.
location = requested city, country = required work country. Distinguish a technology (Go, Java)
from a place. Use remote=only for remote-only, include for remote also fine, any to remove a remote
restriction. internship=true only if internships requested, false if cleared. new_days=1 since
yesterday, 7 for last week, null to clear. Clear old geographic fields only when specifically replaced.
For detail requests updates must be {}.
Examples:
'Python backend internships in Bengaluru' -> {"tool":"search_jobs","updates":{"query":"Python backend engineering","location":"Bengaluru","internship":true},"rank":1}
'Remote is also fine, but I can only work from India. What is new since yesterday?' -> {"tool":"search_jobs","updates":{"remote":"include","country":"India","new_days":1},"rank":1}
'Tell me more about the second one' -> {"tool":"get_job_details","updates":{},"rank":2}
'Find machine learning roles, any location, including full time' -> {"tool":"search_jobs","updates":{"query":"machine learning","internship":false,"location":null,"country":null,"remote":"any"},"rank":1}
"""


def plan(message, preferences, prior_titles):
    prompt = {"current_preferences": preferences.model_dump(), "previous_results": prior_titles, "message": message}
    # Grammar constrains structure. Pydantic still validates everything at the execution boundary.
    schema = Plan.model_json_schema()
    payload = {"model": MODEL_NAME, "temperature": 0, "max_tokens": 240,
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}],
               "response_format": {"type": "json_schema", "json_schema": {"name": "tool_plan", "schema": schema}}}
    try:
        response = httpx.post(MODEL_API + "/chat/completions", json=payload, timeout=100)
        response.raise_for_status()
        call = Plan.model_validate_json(response.json()["choices"][0]["message"]["content"])
        if call.tool == "get_job_details":
            return call, preferences
        merged = grounded_preferences(message, preferences, call.updates)
        return call, merged
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        raise PlannerUnavailable("The local language model is unavailable or returned an invalid tool call. Try again.") from exc
