import hashlib
import html
from urllib.parse import urlsplit
import httpx
from bs4 import BeautifulSoup
from .db import connect, initialize
from .embedding import document_text, encode
from .geography import geography, is_internship
from .settings import BOARDS


def clean_html(content):
    soup = BeautifulSoup(html.unescape(content), "html.parser")
    for node in soup(["script", "style"]):
        node.decompose()
    for node in soup.find_all(["p", "li", "br", "h2", "h3", "div"]):
        node.append("\n")
    return "\n".join(" ".join(line.split()) for line in soup.get_text(" ").splitlines() if line.strip())


def fetch_board(board):
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
    response = httpx.get(url, params={"content": "true"}, timeout=45)
    response.raise_for_status()
    payload = response.json()
    jobs = payload["jobs"]
    if not isinstance(jobs, list) or len(jobs) != payload["meta"]["total"]:
        raise ValueError("Incomplete board response")
    records = []
    for job in jobs:
        if job.get("internal_job_id") is None:  # Greenhouse prospect pools are not vacancies.
            continue
        if urlsplit(job["absolute_url"]).scheme != "https" or not job["title"].strip():
            raise ValueError("Incomplete job listing")
        records.append({
            "id": f"{board}:{job['id']}", "title": html.unescape(job["title"]).strip(),
            "location": job["location"]["name"], "description": clean_html(job["content"]),
            "url": job["absolute_url"], "source_updated": job["updated_at"],
        })
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Duplicate job IDs in board response")
    return records


def store_board(conn, board, records):
    existing = {j["id"]: j["fingerprint"] for j in conn.execute(
        "SELECT id,fingerprint FROM jobs WHERE board=%s", (board,))}
    changed = []
    for record in records:
        text = document_text(record["title"], record["description"])
        record["fingerprint"] = hashlib.sha256(text.encode()).hexdigest()
        if existing.get(record["id"]) != record["fingerprint"]:
            changed.append(record)
    embeddings = encode([document_text(r["title"], r["description"]) for r in changed]) if changed else []
    for record, embedding in zip(changed, embeddings, strict=True):
        record["embedding"] = str(embedding)
    for r in records:
        r["board"], r["company"] = board, BOARDS.get(board, board)
        r["location_key"], r["countries"], r["region"], r["remote"] = geography(r["location"], r["title"])
        r["internship"] = is_internship(r["title"])

    with conn.cursor() as cur:
        cur.executemany("""
          INSERT INTO jobs (id,board,company,title,location,description,url,source_updated,fingerprint,
                            embedding,location_key,countries,region,remote,internship)
          VALUES (%(id)s,%(board)s,%(company)s,%(title)s,%(location)s,%(description)s,%(url)s,
                  %(source_updated)s,%(fingerprint)s,%(embedding)s::vector,%(location_key)s,
                  %(countries)s,%(region)s,%(remote)s,%(internship)s)
          ON CONFLICT (id) DO UPDATE SET embedding=excluded.embedding, fingerprint=excluded.fingerprint,
              title=excluded.title, description=excluded.description
        """, changed)
        cur.executemany("""
          UPDATE jobs SET location=%(location)s, location_key=%(location_key)s, countries=%(countries)s,
             region=%(region)s, remote=%(remote)s, internship=%(internship)s, url=%(url)s,
             source_updated=%(source_updated)s, description=%(description)s, active=true
          WHERE id=%(id)s
        """, records)
    conn.execute("UPDATE jobs SET active=false WHERE board=%s AND active AND NOT (id=ANY(%s::text[]))",
                 (board, [r["id"] for r in records]))
    return len(changed)


def sync_board(board, *, force=True):
    with connect() as conn:
        if not conn.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s)) AS locked", (board,)).fetchone()["locked"]:
            return "already syncing"
        if not force and conn.execute("""
            SELECT 1 FROM boards WHERE board=%s AND checked_at > now() -
                CASE WHEN last_error IS NULL THEN interval '6 hours' ELSE interval '15 minutes' END
        """, (board,)).fetchone():
            return "fresh"
        try:
            with conn.transaction():  # Savepoint keeps a failed refresh out of the live index.
                rows = fetch_board(board)
                changed = store_board(conn, board, rows)
                conn.execute("""
                  INSERT INTO boards(board,checked_at,succeeded_at,count) VALUES (%s,now(),now(),%s)
                  ON CONFLICT(board) DO UPDATE SET checked_at=now(), succeeded_at=now(),
                    count=excluded.count, last_error=NULL
                """, (board, len(rows)))
        except Exception as exc:
            conn.execute("""INSERT INTO boards(board,last_error) VALUES (%s,%s) ON CONFLICT(board)
                         DO UPDATE SET checked_at=now(),last_error=excluded.last_error""",
                         (board, str(exc)[:350]))
            return f"failed: {exc}"
        return f"{len(rows)} active, {changed} embedded"


def sync_all(force=False):
    results = {}
    for board in BOARDS:
        results[board] = sync_board(board, force=force)
        if results[board] != "fresh":
            print(f"{board}: {results[board]}", flush=True)
    return results


if __name__ == "__main__":
    initialize()
    statuses = sync_all(force=True)
    raise SystemExit(int(any(s.startswith("failed:") for s in statuses.values())))
