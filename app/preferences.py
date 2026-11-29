"""Ground model-proposed filter changes in what the user actually wrote."""
import re
from .geography import normalize, country_key, PLACES
from .models import Preferences

SKILLS = re.compile(r"(?<!\w)(?:Python|FastAPI|PostgreSQL|Postgres|SQL|JavaScript|TypeScript|React|Java|Golang|Rust|C\+\+|Kubernetes|Docker|PyTorch|Figma|Excel|Spark|Scala|AWS|Azure)(?!\w)", re.I)
REMOTE = r"\b(remote|remotely|wfh|work from home|home[- ]based)\b"
TIME = r"\b(days?|weeks?|months?|yesterday|today|newest|recent|fresh|anytime|all time)\b"
INTERNS = r"\b(interns?|internships?|co[- ]?ops?|student placements?)\b"
CLEAR_PLACE = r"\b(anywhere|any (?:city|country|location)|all (?:cities|countries|locations)|(?:clear|remove|drop) (?:the |my )?(?:location|country|city))\b"


def grounded_preferences(message, current, proposed):
    text = normalize(message)
    changes = proposed.model_dump(exclude_unset=True)
    for key in ("location", "country"):
        if key not in changes:
            continue
        value = normalize(changes[key])
        if not value:
            if not re.search(CLEAR_PLACE, text):
                changes.pop(key)
        elif value not in text and not (key == "country" and any(
                re.search(r"\b" + re.escape(alias) + r"\b", text) for alias in PLACES.get(country_key(value), ()))):
            changes.pop(key)
    if re.search(CLEAR_PLACE, text):
        changes.update(location=None, country=None)
    if not re.search(TIME, text):
        changes.pop("new_days", None)
    elif "yesterday" in text or "today" in text:
        changes["new_days"] = 1
    elif re.search(r"\b(last|past|this) week\b", text):
        changes["new_days"] = 7
    if not re.search(INTERNS + r"|full[- ]time|any (?:role|job) type", text):
        changes.pop("internship", None)
    if re.search(INTERNS, text) and not re.search(r"\b(no|exclude|except|excluding|skip|including full[- ]time)\b", text):
        changes["internship"] = True
    if re.search(r"on[- ]?site only|in[- ]person only|no remote|exclude remote", text):
        changes["remote"] = "onsite"
    elif re.search(REMOTE, text):
        if re.search(r"(?:no|exclude|except|not interested in) remote|on[- ]site only", text):
            changes["remote"] = "onsite"
        elif re.search(r"\b(also|either|fine|open to|including|include|okay|ok|or remote|prefer)\b", text):
            changes["remote"] = "include"
        else:
            changes["remote"] = "only"
    elif not re.search(r"any work arrangement|remove .*remote", text):
        changes.pop("remote", None)
    focus = changes.get("query", "")
    if focus:
        terms = set(re.findall(r"\w+", normalize(focus))) - {
            "job","jobs","role","roles","remote","intern","internships","internship","india","location","new","work"}
        if current.query and not any(term in text for term in terms):
            changes.pop("query", None)
    if "query" in changes or SKILLS.search(message):
        focus = changes.get("query") or current.query
        if current.query and SKILLS.search(message) and re.search(r"\b(also (?:use|know|have)|add|in addition to)\b", text):
            focus = current.query
        skills = dict.fromkeys(match.group() for match in SKILLS.finditer(message))
        extras = [skill for skill in skills if not re.search(re.escape(skill) + r"(?!\w)", focus, re.I)]
        changes["query"] = " ".join([focus, *extras]).strip()[:350]
    updated = Preferences(**(current.model_dump() | changes))
    # Internship is already a hard filter. Ranking that word again rewards unrelated
    # intern postings for repeating their employment type in the title or body.
    if updated.internship:
        updated.query = " ".join(re.sub(INTERNS, " ", updated.query, flags=re.I).split())
    return updated
